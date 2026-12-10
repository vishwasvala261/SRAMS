package com.srams.app.citizen.ui.screens.department

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.srams.app.citizen.di.AppContainer
import com.srams.app.citizen.ui.components.EmptyState
import com.srams.app.citizen.ui.components.ErrorState
import com.srams.app.citizen.ui.components.LoadingState
import com.srams.app.citizen.ui.components.PrimaryButton
import com.srams.app.citizen.ui.components.ScreenDebugState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DepartmentSelectionScreen(
    selectedDepartment: String,
    onConfirmDepartment: (String) -> Unit,
    onBack: () -> Unit,
    initialState: ScreenDebugState = ScreenDebugState.CONTENT
) {
    val viewModel: DepartmentViewModel = viewModel(factory = AppContainer.departmentViewModelFactory)
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Select Department") },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background
                ),
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Rounded.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(20.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            when (initialState) {
                ScreenDebugState.LOADING -> LoadingState("Loading states and departments...")
                ScreenDebugState.ERROR -> ErrorState(onRetry = viewModel::retryStates)
                ScreenDebugState.EMPTY -> EmptyState(
                    title = "No active departments",
                    message = "There are no active road departments listed yet."
                )
                ScreenDebugState.CONTENT -> {
                    Text(
                        text = "Choose where your road report should be routed.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    LocationDropdownField(
                        label = "State",
                        placeholder = "Select state",
                        selected = uiState.selectedState,
                        fieldState = uiState.statesState,
                        onSelect = viewModel::onStateSelected,
                        onRetry = viewModel::retryStates
                    )
                    LocationDropdownField(
                        label = "District",
                        placeholder = "Select state first",
                        selected = uiState.selectedDistrict,
                        fieldState = uiState.districtsState,
                        onSelect = viewModel::onDistrictSelected,
                        onRetry = viewModel::retryDistricts
                    )
                    LocationDropdownField(
                        label = "Governing Body Type",
                        placeholder = "Select body type",
                        selected = uiState.selectedBodyType,
                        fieldState = uiState.bodyTypesState,
                        onSelect = viewModel::onBodyTypeSelected,
                        onRetry = viewModel::retryBodyTypes
                    )
                    LocationDropdownField(
                        label = "Governing Body",
                        placeholder = "Select district and body type first",
                        selected = uiState.selectedBody,
                        fieldState = uiState.bodiesState,
                        onSelect = viewModel::onBodySelected,
                        onRetry = viewModel::retryBodies
                    )

                    val deptState = uiState.departmentStepState
                    if (deptState is DepartmentStepState.DepartmentsPending) {
                        Card(
                            colors = CardDefaults.cardColors(
                                containerColor = MaterialTheme.colorScheme.secondaryContainer
                            )
                        ) {
                            Text(
                                text = deptState.message,
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSecondaryContainer,
                                modifier = Modifier.padding(16.dp)
                            )
                        }
                    }

                    PrimaryButton(
                        text = "Confirm & continue",
                        enabled = uiState.canConfirm,
                        onClick = { onConfirmDepartment(selectedDepartment) }
                    )
                }
            }
        }
    }
}
