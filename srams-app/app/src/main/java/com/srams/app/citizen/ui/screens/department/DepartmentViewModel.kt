package com.srams.app.citizen.ui.screens.department

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.srams.app.citizen.data.repo.LocationOption
import com.srams.app.citizen.data.repo.LocationRepository
import com.srams.app.citizen.util.AppResult
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/*
 * Stage 3 Test Checklist:
 * 1. Start Flask backend on port 5000 (`backend/`).
 * 2. Open Select Department: confirm States and Governing Body Types load from backend.
 * 3. Pick a State: confirm Districts load for that state's `code`.
 * 4. Pick a District and a Governing Body Type: confirm Governing Bodies load.
 * 5. Pick a Governing Body: confirm `DepartmentsPending` notice appears and Confirm stays disabled.
 * 6. Stop Flask mid-test and change a selection or tap Retry: confirm inline Error + Retry, then recover.
 */

sealed interface FieldLoadState {
    data object Idle : FieldLoadState
    data object Loading : FieldLoadState
    data class Content(val options: List<LocationOption>) : FieldLoadState
    data object Empty : FieldLoadState
    data class Error(val message: String) : FieldLoadState
}

sealed interface DepartmentStepState {
    data object NotSelected : DepartmentStepState
    data class DepartmentsPending(val message: String) : DepartmentStepState
}

data class DepartmentUiState(
    val statesState: FieldLoadState = FieldLoadState.Loading,
    val selectedState: LocationOption? = null,
    val districtsState: FieldLoadState = FieldLoadState.Idle,
    val selectedDistrict: LocationOption? = null,
    val bodyTypesState: FieldLoadState = FieldLoadState.Loading,
    val selectedBodyType: LocationOption? = null,
    val bodiesState: FieldLoadState = FieldLoadState.Idle,
    val selectedBody: LocationOption? = null,
    val departmentStepState: DepartmentStepState = DepartmentStepState.NotSelected
) {
    // Temporary Stage 5 bypass: allow proceeding once Governing Body is chosen while GET /api/departments is pending
    val canConfirm: Boolean get() = selectedBody != null
}

class DepartmentViewModel(
    private val repository: LocationRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(DepartmentUiState())
    val uiState: StateFlow<DepartmentUiState> = _uiState.asStateFlow()

    private var districtsJob: Job? = null
    private var bodiesJob: Job? = null

    init {
        loadStates()
        loadBodyTypes()
    }

    fun retryStates() = loadStates()
    fun retryBodyTypes() = loadBodyTypes()
    fun retryDistricts() {
        val stateCode = _uiState.value.selectedState?.code ?: return
        loadDistricts(stateCode)
    }

    fun retryBodies() {
        val current = _uiState.value
        val districtCode = current.selectedDistrict?.code ?: return
        val typeCode = current.selectedBodyType?.code ?: return
        loadBodies(districtCode, typeCode, current.selectedState?.code)
    }

    fun onStateSelected(option: LocationOption) {
        _uiState.update {
            it.copy(
                selectedState = option,
                selectedDistrict = null,
                districtsState = FieldLoadState.Loading,
                selectedBody = null,
                bodiesState = FieldLoadState.Idle,
                departmentStepState = DepartmentStepState.NotSelected
            )
        }
        loadDistricts(option.code)
    }

    fun onDistrictSelected(option: LocationOption) {
        val current = _uiState.value
        val nextBodiesState = if (current.selectedBodyType != null) FieldLoadState.Loading else FieldLoadState.Idle
        _uiState.update {
            it.copy(
                selectedDistrict = option,
                selectedBody = null,
                bodiesState = nextBodiesState,
                departmentStepState = DepartmentStepState.NotSelected
            )
        }
        val typeCode = current.selectedBodyType?.code ?: return
        loadBodies(option.code, typeCode, current.selectedState?.code)
    }

    fun onBodyTypeSelected(option: LocationOption) {
        val current = _uiState.value
        val nextBodiesState = if (current.selectedDistrict != null) FieldLoadState.Loading else FieldLoadState.Idle
        _uiState.update {
            it.copy(
                selectedBodyType = option,
                selectedBody = null,
                bodiesState = nextBodiesState,
                departmentStepState = DepartmentStepState.NotSelected
            )
        }
        val districtCode = current.selectedDistrict?.code ?: return
        loadBodies(districtCode, option.code, current.selectedState?.code)
    }

    fun onBodySelected(option: LocationOption) {
        _uiState.update {
            it.copy(
                selectedBody = option,
                departmentStepState = DepartmentStepState.DepartmentsPending(
                    "Active departments for ${option.name} will load once GET /api/departments is available on the backend."
                )
            )
        }
    }

    private fun loadStates() {
        _uiState.update { it.copy(statesState = FieldLoadState.Loading) }
        viewModelScope.launch {
            val result = repository.getStates()
            _uiState.update { it.copy(statesState = result.toFieldState()) }
        }
    }

    private fun loadBodyTypes() {
        _uiState.update { it.copy(bodyTypesState = FieldLoadState.Loading) }
        viewModelScope.launch {
            val result = repository.getBodyTypes()
            _uiState.update { it.copy(bodyTypesState = result.toFieldState()) }
        }
    }

    private fun loadDistricts(stateCode: String) {
        districtsJob?.cancel()
        districtsJob = viewModelScope.launch {
            val result = repository.getDistricts(stateCode)
            _uiState.update { it.copy(districtsState = result.toFieldState()) }
        }
    }

    private fun loadBodies(districtCode: String, bodyTypeCode: String, stateCode: String?) {
        bodiesJob?.cancel()
        bodiesJob = viewModelScope.launch {
            val result = repository.getGoverningBodies(districtCode, bodyTypeCode, stateCode)
            _uiState.update { it.copy(bodiesState = result.toFieldState()) }
        }
    }

    private fun AppResult<List<LocationOption>>.toFieldState(): FieldLoadState = when (this) {
        is AppResult.Success -> if (data.isEmpty()) FieldLoadState.Empty else FieldLoadState.Content(data)
        is AppResult.Error -> FieldLoadState.Error(message)
    }
}
