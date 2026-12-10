package com.srams.app.engineer.ui.screens.form

import com.srams.app.engineer.data.api.AssignmentPrefillResult
import com.srams.app.engineer.data.api.EngineerInspectionFormClient
import com.srams.app.engineer.data.api.InspectionDetailResult
import com.srams.app.engineer.data.mock.InspectionFormState
import com.srams.app.engineer.data.mock.InspectionOptions
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update

object InspectionFormSync {
    suspend fun loadDraft(
        inspectionId: String,
        stateFlow: MutableStateFlow<InspectionFormState>,
        onUnauthorized: () -> Unit
    ) {
        when (val res = EngineerInspectionFormClient.getInspection(inspectionId)) {
            is InspectionDetailResult.Unauthorized -> onUnauthorized()
            is InspectionDetailResult.Failure ->
                stateFlow.update { it.copy(bannerMessage = res.message, bannerIsError = true) }
            is InspectionDetailResult.Success ->
                stateFlow.update { it.applyDraftRecord(res.inspection) }
        }
    }

    suspend fun loadAssignmentPrefill(
        assignmentId: String,
        hasExplicitDraft: Boolean,
        stateFlow: MutableStateFlow<InspectionFormState>,
        onUnauthorized: () -> Unit
    ) {
        when (val res = EngineerInspectionFormClient.getAssignment(assignmentId)) {
            is AssignmentPrefillResult.Unauthorized -> onUnauthorized()
            is AssignmentPrefillResult.Failure ->
                stateFlow.update { it.copy(bannerMessage = res.message, bannerIsError = true) }
            is AssignmentPrefillResult.Success -> {
                val asgn = res.assignment
                val activeDraftId = asgn.activeDraftId?.trim()?.takeIf { it.isNotBlank() }
                stateFlow.update { state ->
                    val useAsgnRoad = state.inspectionId.isBlank()
                    state.copy(
                        assignmentId = asgn.assignmentId,
                        isAssignedMode = true,
                        deadlineDisplay = asgn.deadlineDisplay,
                        inspectionId = state.inspectionId.ifBlank { activeDraftId.orEmpty() },
                        roadId = if (useAsgnRoad && "road_id" !in state.editedFields) asgn.roadId else state.roadId,
                        roadName = if (useAsgnRoad && "road_name" !in state.editedFields) asgn.roadName else state.roadName,
                        roadLocation = if (useAsgnRoad && "road_location" !in state.editedFields) asgn.location else state.roadLocation,
                        fieldErrors = state.fieldErrors - setOf("road_id", "road_name", "road_location")
                    )
                }
                if (!hasExplicitDraft && activeDraftId != null) loadDraft(activeDraftId, stateFlow, onUnauthorized)
            }
        }
    }

    suspend fun saveDraftAndPhotos(
        stateFlow: MutableStateFlow<InspectionFormState>,
        onUnauthorized: () -> Unit
    ) {
        val savedId = saveDraftStep(stateFlow, onUnauthorized) ?: run {
            stateFlow.update { it.copy(isSavingDraft = false) }; return
        }
        val uploadedOk = uploadPendingPhotos(savedId, stateFlow, onUnauthorized)
        stateFlow.update {
            if (uploadedOk) it.copy(
                isSavingDraft = false,
                bannerMessage = "Draft $savedId saved. You can continue your inspection or resume it later from My Inspections.",
                bannerIsError = false
            ) else it.copy(isSavingDraft = false)
        }
    }

    suspend fun submitFlow(
        stateFlow: MutableStateFlow<InspectionFormState>,
        onUnauthorized: () -> Unit
    ) {
        val savedId = saveDraftStep(stateFlow, onUnauthorized) ?: run {
            stateFlow.update { it.copy(isSubmitting = false, showSubmitConfirm = false) }; return
        }
        if (!uploadPendingPhotos(savedId, stateFlow, onUnauthorized)) {
            stateFlow.update { it.copy(isSubmitting = false, showSubmitConfirm = false) }; return
        }
        val serverCount = stateFlow.value.backendPhotoCount
        if (serverCount < InspectionOptions.MIN_INSPECTION_PHOTOS) {
            val msg = "At least ${InspectionOptions.MIN_INSPECTION_PHOTOS} road photographs are required before submission ($serverCount/${InspectionOptions.MIN_INSPECTION_PHOTOS} uploaded)."
            stateFlow.update {
                it.copy(isSubmitting = false, showSubmitConfirm = false, fieldErrors = it.fieldErrors + ("photographs" to msg), bannerMessage = msg, bannerIsError = true)
            }
            return
        }
        when (val res = EngineerInspectionFormClient.submitInspection(savedId, stateFlow.value)) {
            is InspectionDetailResult.Unauthorized -> {
                stateFlow.update { it.copy(isSubmitting = false, showSubmitConfirm = false) }; onUnauthorized()
            }
            is InspectionDetailResult.Failure -> applyFailure(stateFlow, res, submitting = true)
            is InspectionDetailResult.Success -> stateFlow.update {
                it.copy(
                    isSubmitting = false, inspectionId = res.inspection.inspectionId,
                    backendPhotoCount = res.inspection.photoCount, showSubmitConfirm = false,
                    submittedInspectionId = res.inspection.inspectionId, bannerMessage = null, bannerIsError = false
                )
            }
        }
    }

    private suspend fun saveDraftStep(
        stateFlow: MutableStateFlow<InspectionFormState>,
        onUnauthorized: () -> Unit
    ): String? = when (val res = EngineerInspectionFormClient.saveDraft(stateFlow.value)) {
        is InspectionDetailResult.Unauthorized -> { onUnauthorized(); null }
        is InspectionDetailResult.Failure -> { applyFailure(stateFlow, res); null }
        is InspectionDetailResult.Success -> {
            stateFlow.update { it.copy(inspectionId = res.inspection.inspectionId, backendPhotoCount = res.inspection.photoCount) }
            res.inspection.inspectionId
        }
    }

    private suspend fun uploadPendingPhotos(
        inspectionId: String,
        stateFlow: MutableStateFlow<InspectionFormState>,
        onUnauthorized: () -> Unit
    ): Boolean {
        val pending = stateFlow.value.photographs.filter { !it.isUploaded && it.localPath != null }
        if (pending.isNotEmpty()) {
            stateFlow.update { it.copy(isUploadingPhotos = true) }
            for (photo in pending) {
                val path = photo.localPath ?: continue
                when (val res = EngineerInspectionFormClient.uploadSinglePhoto(inspectionId, path)) {
                    is InspectionDetailResult.Unauthorized -> {
                        stateFlow.update { it.copy(isUploadingPhotos = false) }; onUnauthorized(); return false
                    }
                    is InspectionDetailResult.Failure -> {
                        applyFailure(stateFlow, res, uploading = true); return false
                    }
                    is InspectionDetailResult.Success -> stateFlow.update { state ->
                        state.copy(
                            photographs = state.photographs.map { if (it.photoId == photo.photoId) it.copy(isUploaded = true) else it },
                            backendPhotoCount = res.inspection.photoCount,
                            bannerMessage = "${res.inspection.photoCount} / ${InspectionOptions.MIN_INSPECTION_PHOTOS} photographs uploaded",
                            bannerIsError = false
                        )
                    }
                }
            }
        }
        return when (val verifyRes = EngineerInspectionFormClient.getInspection(inspectionId)) {
            is InspectionDetailResult.Unauthorized -> {
                stateFlow.update { it.copy(isUploadingPhotos = false) }; onUnauthorized(); false
            }
            is InspectionDetailResult.Failure -> { applyFailure(stateFlow, verifyRes, uploading = true); false }
            is InspectionDetailResult.Success -> {
                stateFlow.update { it.applyDraftRecord(verifyRes.inspection).copy(isUploadingPhotos = false) }; true
            }
        }
    }

    private fun applyFailure(
        stateFlow: MutableStateFlow<InspectionFormState>,
        res: InspectionDetailResult.Failure,
        submitting: Boolean = false,
        uploading: Boolean = false
    ) {
        stateFlow.update {
            it.copy(
                isSubmitting = if (submitting) false else it.isSubmitting,
                isUploadingPhotos = if (uploading) false else it.isUploadingPhotos,
                showSubmitConfirm = if (submitting) false else it.showSubmitConfirm,
                fieldErrors = it.fieldErrors + res.fields,
                bannerMessage = res.fields["photographs"] ?: res.fields.values.firstOrNull() ?: res.message,
                bannerIsError = true
            )
        }
    }
}
