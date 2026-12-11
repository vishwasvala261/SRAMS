package com.srams.app.engineer.ui.screens.detail

import androidx.lifecycle.ViewModel
import com.srams.app.engineer.data.mock.InspectionDetailRecord
import com.srams.app.engineer.data.mock.MockInspectionDetails
import com.srams.app.engineer.data.mock.UiState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

class InspectionDetailViewModel : ViewModel() {
    private val _uiState = MutableStateFlow<UiState<InspectionDetailRecord>>(UiState.Loading)
    val uiState: StateFlow<UiState<InspectionDetailRecord>> = _uiState.asStateFlow()

    fun loadInspection(inspectionId: String) {
        val record = MockInspectionDetails.findById(inspectionId)
        _uiState.value = if (record != null) {
            UiState.Success(record)
        } else {
            UiState.Error("The requested inspection record could not be loaded.")
        }
    }
}
