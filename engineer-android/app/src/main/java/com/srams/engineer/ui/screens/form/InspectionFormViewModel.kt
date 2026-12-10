package com.srams.engineer.ui.screens.form

import androidx.lifecycle.ViewModel
import com.srams.engineer.data.mock.InspectionFormState
import com.srams.engineer.data.mock.InspectionOptions
import com.srams.engineer.data.mock.InspectionPhotoItem
import com.srams.engineer.data.mock.MockEngineerData
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class InspectionFormViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(InspectionFormState())
    val uiState: StateFlow<InspectionFormState> = _uiState.asStateFlow()

    private var initializedKey: String? = null

    fun initForm(assignmentId: String?, draftId: String?) {
        val key = "${assignmentId.orEmpty()}|${draftId.orEmpty()}"
        if (initializedKey == key) return
        initializedKey = key

        val profile = MockEngineerData.profile
        val assignment = assignmentId?.let { id ->
            MockEngineerData.assignments.find { it.assignmentId == id }
        }
        val draft = draftId?.let { id ->
            MockEngineerData.inspections.find { it.inspectionId == id }
        }
        val samplePhotos = if (draft != null) {
            (1..draft.photoCount).map { idx ->
                InspectionPhotoItem("PH-$idx", "road_photo_$idx.jpg", "1.4 MB")
            }
        } else {
            emptyList()
        }

        _uiState.value = InspectionFormState(
            inspectionId = draft?.inspectionId ?: "",
            assignmentId = assignment?.assignmentId ?: draft?.assignmentId,
            isAssignedMode = assignment != null,
            deadlineDisplay = assignment?.deadlineDisplay ?: "",
            inspectionDate = draft?.inspectionDate ?: "2026-12-10",
            inspectionTime = draft?.inspectionTime ?: "19:15",
            engineerName = profile.fullName,
            engineerId = profile.engineerId,
            departmentName = profile.departmentName,
            roadId = assignment?.roadId ?: draft?.roadId ?: "",
            roadName = assignment?.roadName ?: draft?.roadName ?: "",
            roadLocation = assignment?.location ?: draft?.roadLocation ?: "",
            photographs = samplePhotos
        )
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
        _uiState.update { state ->
            val id = state.inspectionId.ifBlank { "INSP-26GJ-0006" }
            state.copy(
                inspectionId = id,
                showSubmitConfirm = false,
                submittedInspectionId = id,
                bannerMessage = null
            )
        }
    }

    fun addProcessedPhoto(path: String, fileName: String, sizeLabel: String) {
        _uiState.update { state ->
            if (state.photographs.size >= InspectionOptions.MAX_INSPECTION_PHOTOS) {
                state.copy(
                    fieldErrors = state.fieldErrors + (
                        "photographs" to "Maximum ${InspectionOptions.MAX_INSPECTION_PHOTOS} photographs can be attached to an inspection."
                    )
                )
            } else {
                val updated = state.photographs + InspectionPhotoItem(
                    photoId = "PH-${System.nanoTime()}",
                    fileName = fileName,
                    fileSizeLabel = sizeLabel,
                    localPath = path
                )
                state.copy(
                    photographs = updated,
                    fieldErrors = state.fieldErrors - "photographs",
                    bannerMessage = null
                )
            }
        }
    }

    fun setPhotoError(message: String) {
        _uiState.update { it.copy(fieldErrors = it.fieldErrors + ("photographs" to message)) }
    }

    fun removePhoto(photoId: String) {
        _uiState.update { state ->
            state.copy(
                photographs = state.photographs.filterNot { it.photoId == photoId },
                fieldErrors = state.fieldErrors - "photographs"
            )
        }
    }

    // Website source: src/pages/engineer/NewInspection.jsx lines 511-583
    fun onNextStep() {
        val state = _uiState.value
        val step = InspectionOptions.WIZARD_STEPS[state.currentStepIndex]
        val errors = InspectionFormValidator.validateStep(step.id, state)
        if (errors.isNotEmpty()) {
            _uiState.update {
                it.copy(
                    fieldErrors = it.fieldErrors + errors,
                    bannerMessage = errors["photographs"]
                        ?: "Please complete the required fields in this section before continuing.",
                    bannerIsError = true
                )
            }
            return
        }
        val nextIdx = (state.currentStepIndex + 1).coerceAtMost(InspectionOptions.WIZARD_STEPS.lastIndex)
        _uiState.update {
            it.copy(
                currentStepIndex = nextIdx,
                maxReachedStepIndex = maxOf(it.maxReachedStepIndex, nextIdx),
                fieldErrors = emptyMap(),
                bannerMessage = null,
                bannerIsError = false
            )
        }
    }

    fun onBackStep() {
        _uiState.update { state ->
            if (state.currentStepIndex == 0) state
            else state.copy(
                currentStepIndex = state.currentStepIndex - 1,
                fieldErrors = emptyMap(),
                bannerMessage = null,
                bannerIsError = false
            )
        }
    }

    fun onJumpToStep(targetIndex: Int) {
        val state = _uiState.value
        if (targetIndex == state.currentStepIndex) return
        if (targetIndex < state.currentStepIndex) {
            _uiState.update {
                it.copy(currentStepIndex = targetIndex, fieldErrors = emptyMap(), bannerMessage = null)
            }
            return
        }
        for (idx in state.currentStepIndex until targetIndex) {
            val stepId = InspectionOptions.WIZARD_STEPS[idx].id
            val errs = InspectionFormValidator.validateStep(stepId, state)
            if (errs.isNotEmpty()) {
                _uiState.update {
                    it.copy(
                        currentStepIndex = idx,
                        fieldErrors = errs,
                        bannerMessage = "Please complete Section $stepId before moving ahead.",
                        bannerIsError = true
                    )
                }
                return
            }
        }
        _uiState.update {
            it.copy(
                currentStepIndex = targetIndex,
                maxReachedStepIndex = maxOf(it.maxReachedStepIndex, targetIndex),
                fieldErrors = emptyMap(),
                bannerMessage = null
            )
        }
    }

    // Website source: src/pages/engineer/NewInspection.jsx lines 421-424
    fun onSaveDraft() {
        _uiState.update { state ->
            val draftId = state.inspectionId.ifBlank { "INSP-26GJ-DRAFT" }
            state.copy(
                inspectionId = draftId,
                bannerMessage = "Draft $draftId saved. You can continue your inspection or resume it later from My Inspections.",
                bannerIsError = false
            )
        }
    }

    private inline fun updateField(key: String, transform: (InspectionFormState) -> InspectionFormState) {
        _uiState.update { state ->
            transform(state).copy(fieldErrors = state.fieldErrors - key)
        }
    }
}
