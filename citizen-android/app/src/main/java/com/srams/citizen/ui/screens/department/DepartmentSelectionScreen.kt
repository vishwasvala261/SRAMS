package com.srams.citizen.ui.screens.department

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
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
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.citizen.data.mock.SampleData
import com.srams.citizen.ui.components.EmptyState
import com.srams.citizen.ui.components.ErrorState
import com.srams.citizen.ui.components.LoadingState
import com.srams.citizen.ui.components.PrimaryButton
import com.srams.citizen.ui.components.ScreenDebugState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DepartmentSelectionScreen(
    selectedDepartment: String,
    onConfirmDepartment: (String) -> Unit,
    onBack: () -> Unit,
    initialState: ScreenDebugState = ScreenDebugState.CONTENT
) {
    var uiState by rememberSaveable { mutableStateOf(initialState) }

    // TODO(Stage 3 & 6): Replace SampleData lists with backend endpoints:
    //  1. GET /api/locations/states
    //  2. GET /api/locations/districts?state_id=
    //  3. GET /api/locations/bodies?district_id=&type=&state_id=
    //  4. GET /api/departments?governing_body_id= (active departments only)
    var state by rememberSaveable { mutableStateOf(SampleData.states.first()) }
    val districts = SampleData.districtsByState[state].orEmpty()
    var district by rememberSaveable { mutableStateOf(districts.firstOrNull().orEmpty()) }
    val corporations = SampleData.corporationsByDistrict[district].orEmpty()
    var corporation by rememberSaveable { mutableStateOf(corporations.firstOrNull().orEmpty()) }
    val activeDepartments = SampleData.departments.filter {
        it.corporationName == corporation && it.isActive
    }
    var department by rememberSaveable {
        mutableStateOf(
            selectedDepartment.ifBlank { activeDepartments.firstOrNull()?.name.orEmpty() }
        )
    }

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
            when (uiState) {
                ScreenDebugState.LOADING -> LoadingState("Loading states and departments...")
                ScreenDebugState.ERROR -> ErrorState(onRetry = { uiState = ScreenDebugState.CONTENT })
                ScreenDebugState.EMPTY -> EmptyState(
                    title = "No active departments",
                    message = "There are no active road departments listed for this corporation yet."
                )
                ScreenDebugState.CONTENT -> {
                    Text(
                        text = "Choose where your road report should be routed.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    DepartmentDropdown(
                        label = "State",
                        selected = state,
                        options = SampleData.states,
                        onSelect = { nextState ->
                            state = nextState
                            val nextDistrict = SampleData.districtsByState[nextState]?.firstOrNull().orEmpty()
                            district = nextDistrict
                            val nextCorp = SampleData.corporationsByDistrict[nextDistrict]?.firstOrNull().orEmpty()
                            corporation = nextCorp
                            department = SampleData.departments
                                .firstOrNull { it.corporationName == nextCorp && it.isActive }?.name.orEmpty()
                        }
                    )
                    DepartmentDropdown(
                        label = "District",
                        selected = district,
                        options = districts,
                        onSelect = { nextDistrict ->
                            district = nextDistrict
                            val nextCorp = SampleData.corporationsByDistrict[nextDistrict]?.firstOrNull().orEmpty()
                            corporation = nextCorp
                            department = SampleData.departments
                                .firstOrNull { it.corporationName == nextCorp && it.isActive }?.name.orEmpty()
                        }
                    )
                    DepartmentDropdown(
                        label = "Corporation",
                        selected = corporation,
                        options = corporations,
                        onSelect = { nextCorp ->
                            corporation = nextCorp
                            department = SampleData.departments
                                .firstOrNull { it.corporationName == nextCorp && it.isActive }?.name.orEmpty()
                        }
                    )
                    DepartmentDropdown(
                        label = "Department",
                        selected = department,
                        options = activeDepartments.map { it.name },
                        onSelect = { department = it }
                    )

                    if (activeDepartments.isEmpty()) {
                        Card(
                            colors = CardDefaults.cardColors(
                                containerColor = MaterialTheme.colorScheme.errorContainer
                            )
                        ) {
                            Text(
                                text = "No active department exists for $corporation. Submission is blocked here.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onErrorContainer,
                                modifier = Modifier.padding(16.dp)
                            )
                        }
                    }

                    PrimaryButton(
                        text = "Confirm & continue",
                        enabled = department.isNotBlank() && activeDepartments.isNotEmpty(),
                        onClick = { onConfirmDepartment(department) }
                    )
                }
            }
        }
    }
}
