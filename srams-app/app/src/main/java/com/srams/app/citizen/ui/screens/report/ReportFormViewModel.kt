package com.srams.app.citizen.ui.screens.report

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.srams.app.citizen.data.local.ReportDraft
import com.srams.app.citizen.data.local.ReportDraftStore
import com.srams.app.citizen.data.mock.ProblemDuration
import com.srams.app.citizen.data.mock.ProblemType
import com.srams.app.citizen.location.DeviceLocationProvider
import com.srams.app.citizen.util.AppResult
import com.srams.app.citizen.util.Validators
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class LocationCaptureUiState(
    val isFetchingGps: Boolean = false,
    val permissionDenied: Boolean = false,
    val errorMessage: String? = null
)

class ReportFormViewModel(
    private val draftStore: ReportDraftStore,
    private val locationProvider: DeviceLocationProvider
) : ViewModel() {

    val draft: StateFlow<ReportDraft> = draftStore.draftFlow.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = ReportDraft()
    )

    private val _locationUiState = MutableStateFlow(LocationCaptureUiState())
    val locationUiState: StateFlow<LocationCaptureUiState> = _locationUiState.asStateFlow()

    init {
        viewModelScope.launch {
            draftStore.ensureReportUuid()
        }
    }

    fun onProblemTypeSelected(type: ProblemType) {
        viewModelScope.launch { draftStore.updateProblemType(type) }
    }

    fun onDurationSelected(duration: ProblemDuration) {
        viewModelScope.launch { draftStore.updateProblemDuration(duration) }
    }

    fun onDescriptionChanged(text: String) {
        val bounded = text.take(Validators.MAX_DESCRIPTION_LENGTH)
        viewModelScope.launch { draftStore.updateDescription(bounded) }
    }

    fun captureDeviceGps() {
        viewModelScope.launch {
            _locationUiState.update {
                it.copy(isFetchingGps = true, permissionDenied = false, errorMessage = null)
            }
            when (val result = locationProvider.fetchCurrentLocation()) {
                is AppResult.Success -> {
                    draftStore.updateLocation(
                        latitude = result.data.latitude,
                        longitude = result.data.longitude,
                        accuracyM = result.data.accuracyM,
                        source = "gps_confirmed"
                    )
                    _locationUiState.update { it.copy(isFetchingGps = false) }
                }
                is AppResult.Error -> {
                    _locationUiState.update {
                        it.copy(isFetchingGps = false, errorMessage = result.message)
                    }
                }
            }
        }
    }

    fun onLocationPermissionDenied() {
        _locationUiState.update {
            it.copy(
                isFetchingGps = false,
                permissionDenied = true,
                errorMessage = "Location permission was denied. You can still place the pin manually below."
            )
        }
    }

    fun placePlaceholderPin(latitude: Double, longitude: Double, accuracyM: Float) {
        viewModelScope.launch {
            _locationUiState.update { it.copy(errorMessage = null) }
            draftStore.updateLocation(
                latitude = latitude,
                longitude = longitude,
                accuracyM = accuracyM,
                source = "placeholder_test"
            )
        }
    }

    fun onShareContactChanged(enabled: Boolean) {
        viewModelScope.launch { draftStore.updateShareContact(enabled) }
    }
}
