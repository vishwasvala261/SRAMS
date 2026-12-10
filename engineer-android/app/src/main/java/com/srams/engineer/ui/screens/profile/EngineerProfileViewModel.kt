package com.srams.engineer.ui.screens.profile

import androidx.lifecycle.ViewModel
import com.srams.engineer.data.mock.EngineerProfile
import com.srams.engineer.data.mock.MockEngineerData
import com.srams.engineer.data.mock.UiState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

class EngineerProfileViewModel : ViewModel() {
    private val _uiState = MutableStateFlow<UiState<EngineerProfile>>(UiState.Loading)
    val uiState: StateFlow<UiState<EngineerProfile>> = _uiState.asStateFlow()

    init {
        loadProfile()
    }

    fun loadProfile() {
        _uiState.value = UiState.Success(MockEngineerData.profile)
    }
}
