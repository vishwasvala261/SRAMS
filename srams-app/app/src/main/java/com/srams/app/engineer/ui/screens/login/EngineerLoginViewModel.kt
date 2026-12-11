package com.srams.app.engineer.ui.screens.login

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.srams.app.engineer.data.api.EngineerAuthClient
import com.srams.app.engineer.data.api.EngineerLoginResult
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class EngineerLoginUiState(
    val departmentId: String = "",
    val engineerId: String = "",
    val password: String = "",
    val showPassword: Boolean = false,
    val departmentIdError: String? = null,
    val engineerIdError: String? = null,
    val passwordError: String? = null,
    val authError: String? = null,
    val isVerifying: Boolean = false
)

private val ID_PATTERN = Regex("^[A-Za-z0-9][A-Za-z0-9\\-_/]{2,31}$")

class EngineerLoginViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(EngineerLoginUiState())
    val uiState: StateFlow<EngineerLoginUiState> = _uiState.asStateFlow()

    fun onDepartmentIdChange(value: String) {
        _uiState.update { it.copy(departmentId = value, departmentIdError = null, authError = null) }
    }

    fun onEngineerIdChange(value: String) {
        _uiState.update { it.copy(engineerId = value, engineerIdError = null, authError = null) }
    }

    fun onPasswordChange(value: String) {
        _uiState.update { it.copy(password = value, passwordError = null, authError = null) }
    }

    fun onToggleShowPassword() {
        _uiState.update { it.copy(showPassword = !it.showPassword) }
    }

    fun validateAndProceed(onSuccess: () -> Unit) {
        val current = _uiState.value
        if (current.isVerifying) return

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
                passwordError = passErr,
                authError = null
            )
        }

        if (deptErr != null || engErr != null || passErr != null) return

        _uiState.update { it.copy(isVerifying = true) }
        viewModelScope.launch {
            when (val result = EngineerAuthClient.login(dept, eng, pass)) {
                is EngineerLoginResult.Success -> {
                    _uiState.update { it.copy(password = "", isVerifying = false) }
                    onSuccess()
                }
                is EngineerLoginResult.Failure -> {
                    _uiState.update {
                        it.copy(
                            password = "",
                            isVerifying = false,
                            departmentIdError = result.fields["department_id"] ?: it.departmentIdError,
                            engineerIdError = result.fields["engineer_id"] ?: it.engineerIdError,
                            passwordError = result.fields["password"] ?: it.passwordError,
                            authError = result.message
                        )
                    }
                }
            }
        }
    }
}
