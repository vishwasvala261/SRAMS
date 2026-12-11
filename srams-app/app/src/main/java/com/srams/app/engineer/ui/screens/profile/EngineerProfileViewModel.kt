package com.srams.app.engineer.ui.screens.profile

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.srams.app.engineer.data.api.EngineerAuthClient
import com.srams.app.engineer.data.api.EngineerDetailsResult
import com.srams.app.engineer.data.mock.EngineerProfile
import com.srams.app.engineer.data.mock.UiState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class EngineerProfileViewModel : ViewModel() {
    private val _uiState = MutableStateFlow<UiState<EngineerProfile>>(UiState.Loading)
    val uiState: StateFlow<UiState<EngineerProfile>> = _uiState.asStateFlow()

    private val _unauthorized = MutableStateFlow(false)
    val unauthorized: StateFlow<Boolean> = _unauthorized.asStateFlow()

    init {
        loadProfile()
    }

    fun loadProfile() {
        _uiState.value = UiState.Loading
        viewModelScope.launch {
            when (val res = EngineerAuthClient.fetchDetails()) {
                is EngineerDetailsResult.Unauthorized -> _unauthorized.value = true
                is EngineerDetailsResult.Failure -> _uiState.value = UiState.Error(res.message)
                is EngineerDetailsResult.Success -> {
                    val d = res.profile
                    _uiState.value = UiState.Success(
                        EngineerProfile(
                            engineerId = d.engineerId,
                            fullName = d.fullName,
                            designation = d.designation,
                            departmentId = d.departmentId,
                            departmentName = d.departmentName,
                            state = d.state,
                            district = d.district,
                            dateOfBirth = d.dateOfBirth,
                            mobileNumber = d.mobileNumber,
                            email = d.email,
                            joiningDate = d.joiningDate,
                            qualification = d.qualification
                        )
                    )
                }
            }
        }
    }
}
