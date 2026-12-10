package com.srams.app.engineer.ui.screens.form

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.srams.app.engineer.data.api.EngineerSessionStore
import com.srams.app.engineer.data.mock.InspectionFormState
import com.srams.app.engineer.data.mock.InspectionOptions
import com.srams.app.engineer.data.mock.InspectionPhotoItem
import com.srams.app.engineer.data.mock.MockEngineerData
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class InspectionFormViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(InspectionFormState())
    val uiState: StateFlow<InspectionFormState> = _uiState.asStateFlow()

    private val _unauthorized = MutableStateFlow(false)
    val unauthorized: StateFlow<Boolean> = _unauthorized.asStateFlow()

    private var initializedKey: String? = null

    fun initForm(assignmentId: String?, draftId: String?) {
        val key = "${assignmentId.orEmpty()}|${draftId.orEmpty()}"
        if (initializedKey == key) return
        initializedKey = key

        val liveEng = EngineerSessionStore.engineer
        val profile = MockEngineerData.profile
        val cleanAssignmentId = assignmentId?.trim()?.takeIf { it.isNotBlank() }
        val cleanDraftId = draftId?.trim()?.takeIf { it.isNotBlank() }

        _uiState.value = InspectionFormState(
            inspectionId = cleanDraftId ?: "",
            assignmentId = cleanAssignmentId,
            isAssignedMode = cleanAssignmentId != null,
            inspectionDate = "2026-12-10",
            inspectionTime = "19:15",
            engineerName = liveEng?.fullName?.takeIf { it.isNotBlank() } ?: profile.fullName,
            engineerId = liveEng?.engineerId?.takeIf { it.isNotBlank() } ?: profile.engineerId,
            departmentName = liveEng?.departmentName?.takeIf { it.isNotBlank() } ?: profile.departmentName
        )

        if (cleanDraftId != null) {
            viewModelScope.launch {
                InspectionFormSync.loadDraft(cleanDraftId, _uiState) { _unauthorized.value = true }
            }
        }
        if (cleanAssignmentId != null) {
            viewModelScope.launch {
                InspectionFormSync.loadAssignmentPrefill(
                    cleanAssignmentId,
                    hasExplicitDraft = cleanDraftId != null,
                    stateFlow = _uiState
                ) { _unauthorized.value = true }
            }
        }
    }

    fun updateRoadId(value: String) = updateField("road_id") { it.copy(roadId = value) }
    fun updateRoadName(value: String) = updateField("road_name") { it.copy(roadName = value) }
    fun updateRoadLocation(value: String) = updateField("road_location") { it.copy(roadLocation = value) }
    fun updateAdditionalLocation(value: String) =
        updateField("additional_location_details") { it.copy(additionalLocationDetails = value) }

    fun setDamagePresent(present: Boolean) = _uiState.update { it.withDamagePresent(present) }
    fun toggleDamageType(type: String) = _uiState.update { it.withToggledDamageType(type) }
    fun updateOtherDamageType(value: String) =
        updateField("other_damage_type") { it.copy(otherDamageType = value) }
    fun updateDamageSeverity(value: String) =
        updateField("damage_severity") { it.copy(damageSeverity = value) }
    fun updateDamageRemarks(value: String) =
        updateField("damage_remarks") { it.copy(damageRemarks = value) }

    fun setSafetyCondition(cond: String) = _uiState.update { it.withSafetyCondition(cond) }
    fun toggleSafetyHazard(hazard: String) = _uiState.update { it.withToggledSafetyHazard(hazard) }
    fun updateOtherSafetyHazard(value: String) =
        updateField("other_safety_hazard") { it.copy(otherSafetyHazard = value) }
    fun updateSafetyRemarks(value: String) =
        updateField("safety_remarks") { it.copy(safetyRemarks = value) }

    fun setMaintenanceAction(action: String) = _uiState.update { it.withMaintenanceAction(action) }
    fun updateOtherMaintenanceAction(value: String) =
        updateField("other_maintenance_action") { it.copy(otherMaintenanceAction = value) }
    fun updateMaintenanceDeadline(value: String) =
        updateField("proposed_maintenance_deadline") { it.copy(proposedMaintenanceDeadline = value) }
    fun updateMaintenanceRemarks(value: String) =
        updateField("maintenance_remarks") { it.copy(maintenanceRemarks = value) }

    fun updateRecommendedPriority(value: String) =
        updateField("recommended_priority") { it.copy(recommendedPriority = value) }
    fun updatePriorityJustification(value: String) =
        updateField("priority_justification") { it.copy(priorityJustification = value) }

    fun onOpenSubmitConfirm() {
        val state = _uiState.value
        val allErrors = InspectionFormValidator.validateAll(state)
        if (allErrors.isNotEmpty()) {
            _uiState.update {
                it.copy(
                    fieldErrors = allErrors,
                    bannerMessage = if (allErrors.containsKey("photographs") && allErrors.size == 1) {
                        allErrors["photographs"]
                    } else {
                        "Please resolve all highlighted requirements before submitting the inspection."
                    },
                    bannerIsError = true
                )
            }
            return
        }
        _uiState.update { it.copy(showSubmitConfirm = true, bannerMessage = null) }
    }

    fun onDismissSubmitConfirm() = _uiState.update { it.copy(showSubmitConfirm = false) }

    fun onConfirmSubmit() {
        val snapshot = _uiState.value
        if (snapshot.isSavingDraft || snapshot.isUploadingPhotos || snapshot.isSubmitting) return
        val allErrors = InspectionFormValidator.validateAll(snapshot)
        if (allErrors.isNotEmpty()) {
            _uiState.update {
                it.copy(
                    showSubmitConfirm = false,
                    fieldErrors = allErrors,
                    bannerMessage = allErrors["photographs"]
                        ?: "Please resolve all highlighted requirements before submitting the inspection.",
                    bannerIsError = true
                )
            }
            return
        }
        _uiState.update { it.copy(isSubmitting = true, bannerMessage = null, bannerIsError = false) }
        viewModelScope.launch {
            InspectionFormSync.submitFlow(_uiState) { _unauthorized.value = true }
        }
    }

    fun addProcessedPhoto(path: String, fileName: String, sizeLabel: String) {
        _uiState.update { state ->
            if (state.photographs.size >= InspectionOptions.MAX_INSPECTION_PHOTOS) {
                state.copy(fieldErrors = state.fieldErrors + ("photographs" to "Maximum ${InspectionOptions.MAX_INSPECTION_PHOTOS} photographs can be attached to an inspection."))
            } else {
                val updated = state.photographs + InspectionPhotoItem(
                    photoId = "PH-${System.nanoTime()}",
                    fileName = fileName,
                    fileSizeLabel = sizeLabel,
                    localPath = path
                )
                state.copy(photographs = updated, fieldErrors = state.fieldErrors - "photographs", bannerMessage = null)
            }
        }
    }

    fun setPhotoError(message: String) {
        _uiState.update { it.copy(fieldErrors = it.fieldErrors + ("photographs" to message)) }
    }

    fun removePhoto(photoId: String) {
        _uiState.update { state ->
            state.copy(photographs = state.photographs.filterNot { it.photoId == photoId }, fieldErrors = state.fieldErrors - "photographs")
        }
    }

    // Website source: src/pages/engineer/NewInspection.jsx lines 511-583
    fun onNextStep() = _uiState.update { it.withNextStep() }

    fun onBackStep() = _uiState.update { state ->
        if (state.currentStepIndex == 0) state
        else state.copy(currentStepIndex = state.currentStepIndex - 1, fieldErrors = emptyMap(), bannerMessage = null, bannerIsError = false)
    }

    fun onJumpToStep(targetIndex: Int) = _uiState.update { it.withJumpToStep(targetIndex) }

    // Website source: src/pages/engineer/NewInspection.jsx lines 421-424
    fun onSaveDraft() {
        val snapshot = _uiState.value
        if (snapshot.isSavingDraft || snapshot.isUploadingPhotos || snapshot.isSubmitting) return
        _uiState.update { it.copy(isSavingDraft = true, bannerMessage = null, bannerIsError = false) }
        viewModelScope.launch {
            InspectionFormSync.saveDraftAndPhotos(_uiState) { _unauthorized.value = true }
        }
    }

    private inline fun updateField(key: String, transform: (InspectionFormState) -> InspectionFormState) {
        _uiState.update { state ->
            transform(state).copy(editedFields = state.editedFields + key, fieldErrors = state.fieldErrors - key)
        }
    }
}
