package com.srams.app.engineer.ui.screens.inspections

import androidx.lifecycle.ViewModel
import com.srams.app.engineer.data.mock.InspectionAssignment
import com.srams.app.engineer.data.mock.MockEngineerData
import com.srams.app.engineer.data.mock.UiState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

class MyScheduledInspectionsViewModel : ViewModel() {
    private val _uiState = MutableStateFlow<UiState<List<InspectionAssignment>>>(UiState.Loading)
    val uiState: StateFlow<UiState<List<InspectionAssignment>>> = _uiState.asStateFlow()

    init {
        loadScheduled()
    }

    fun loadScheduled() {
        val items = MockEngineerData.assignments
        _uiState.value = if (items.isEmpty()) {
            UiState.Empty(
                title = "No scheduled inspections assigned",
                message = "You currently have no scheduled inspections assigned by the Administration Department."
            )
        } else {
            UiState.Success(items)
        }
    }
}
