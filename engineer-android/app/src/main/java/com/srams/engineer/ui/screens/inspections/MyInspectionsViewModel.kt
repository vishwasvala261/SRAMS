package com.srams.engineer.ui.screens.inspections

import androidx.lifecycle.ViewModel
import com.srams.engineer.data.mock.InspectionAssignment
import com.srams.engineer.data.mock.InspectionSummary
import com.srams.engineer.data.mock.MockEngineerData
import com.srams.engineer.data.mock.UiState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

enum class InspectionsTab { ASSIGNMENTS, ALL, DRAFT, SUBMITTED }

data class MyInspectionsData(
    val assignments: List<InspectionAssignment>,
    val inspections: List<InspectionSummary>,
    val activeTab: InspectionsTab = InspectionsTab.ASSIGNMENTS,
    val searchQuery: String = ""
)

class MyInspectionsViewModel : ViewModel() {
    private val _uiState = MutableStateFlow<UiState<MyInspectionsData>>(UiState.Loading)
    val uiState: StateFlow<UiState<MyInspectionsData>> = _uiState.asStateFlow()

    init {
        loadData()
    }

    fun loadData() {
        val assignments = MockEngineerData.assignments
        val inspections = MockEngineerData.inspections
        if (assignments.isEmpty() && inspections.isEmpty()) {
            _uiState.value = UiState.Empty(
                title = "No inspections found",
                message = "Start a scheduled or independent road inspection to record observations and photographs."
            )
        } else {
            _uiState.value = UiState.Success(
                MyInspectionsData(assignments = assignments, inspections = inspections)
            )
        }
    }

    fun onTabSelected(tab: InspectionsTab) {
        _uiState.update { state ->
            if (state is UiState.Success) state.copy(data = state.data.copy(activeTab = tab))
            else state
        }
    }

    fun onSearchQueryChange(query: String) {
        _uiState.update { state ->
            if (state is UiState.Success) state.copy(data = state.data.copy(searchQuery = query))
            else state
        }
    }
}
