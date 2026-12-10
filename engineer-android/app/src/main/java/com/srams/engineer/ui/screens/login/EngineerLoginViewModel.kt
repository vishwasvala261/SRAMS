package com.srams.engineer.ui.screens.login

import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class EngineerLoginUiState(
    val departmentId: String = "",
    val engineerId: String = "",
    val password: String = "",
    val showPassword: Boolean = false,
    val departmentIdError: String? = null,
    val engineerIdError: String? = null,
    val passwordError: String? = null,
    val isVerifying: Boolean = false
)

private val ID_PATTERN = Regex("^[A-Za-z0-9][A-Za-z0-9\\-_/]{2,31}$")

class EngineerLoginViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(EngineerLoginUiState())
    val uiState: StateFlow<EngineerLoginUiState> = _uiState.asStateFlow()

    fun onDepartmentIdChange(value: String) {
        _uiState.update { it.copy(departmentId = value, departmentIdError = null) }
    }

    fun onEngineerIdChange(value: String) {
        _uiState.update { it.copy(engineerId = value, engineerIdError = null) }
    }

    fun onPasswordChange(value: String) {
        _uiState.update { it.copy(password = value, passwordError = null) }
    }

    fun onToggleShowPassword() {
        _uiState.update { it.copy(showPassword = !it.showPassword) }
    }

    fun validateAndProceed(onSuccess: () -> Unit) {
        val current = _uiState.value
        val dept = current.departmentId.trim()
        val eng = current.engineerId.trim()
        val pass = current.password

        val deptErr = when {
            dept.isEmpty() -> "Department ID is required."
            !ID_PATTERN.matches(dept) -> "Enter a valid alphanumeric Department ID."
            else -> null
        }
        val engErr = when {
            eng.isEmpty() -> "Engineer ID is required."
            !ID_PATTERN.matches(eng) -> "Enter a valid alphanumeric Engineer ID."
            else -> null
        }
        val passErr = if (pass.isEmpty()) "Password is required." else null

        _uiState.update {
            it.copy(
                departmentIdError = deptErr,
                engineerIdError = engErr,
                passwordError = passErr
            )
        }

        if (deptErr == null && engErr == null && passErr == null) {
            // Login API not connected yet; reachable only from local validation step.
            _uiState.update { it.copy(isVerifying = true) }
            // Login API not connected yet; continue with sample data.
            onSuccess()
        }
    }
}
