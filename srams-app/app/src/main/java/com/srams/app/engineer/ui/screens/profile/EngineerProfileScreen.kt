package com.srams.app.engineer.ui.screens.profile

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.srams.app.engineer.data.mock.UiState
import com.srams.app.engineer.ui.components.EmptyStateView
import com.srams.app.engineer.ui.components.ErrorStateView
import com.srams.app.engineer.ui.components.LoadingStateView
import com.srams.app.engineer.ui.components.StatusPill

// Website source: src/pages/engineer/EngineerDetails.jsx lines 46-199
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EngineerProfileScreen(
    onBack: () -> Unit,
    onUnauthorized: () -> Unit,
    viewModel: EngineerProfileViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val unauthorized by viewModel.unauthorized.collectAsStateWithLifecycle()

    LaunchedEffect(unauthorized) {
        if (unauthorized) onUnauthorized()
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("My Profile") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    titleContentColor = MaterialTheme.colorScheme.onPrimary,
                    navigationIconContentColor = MaterialTheme.colorScheme.onPrimary
                )
            )
        }
    ) { padding ->
        when (val state = uiState) {
            is UiState.Loading -> LoadingStateView(loadingText = "Loading engineer details...", modifier = Modifier.padding(padding))
            is UiState.Empty -> Column(Modifier.padding(padding).padding(16.dp)) {
                EmptyStateView(state.title, state.message)
            }
            is UiState.Error -> Column(Modifier.padding(padding).padding(16.dp)) {
                ErrorStateView(state.message.ifBlank { "Unable to load your profile details right now. Please try again." }, onRetry = viewModel::loadProfile)
            }
            is UiState.Success -> {
                val eng = state.data
                val designation = eng.designation.ifBlank { "Civil Engineer" }
                Column(
                    modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    Text("Verified personal and departmental service details.", style = MaterialTheme.typography.bodyMedium)

                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = MaterialTheme.shapes.large,
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
                    ) {
                        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(eng.fullName, style = MaterialTheme.typography.titleLarge)
                            Text("$designation • ${eng.departmentName}", style = MaterialTheme.typography.bodyMedium)
                            // Website source: src/pages/engineer/EngineerDetails.jsx lines 65-66
                            Text("Engineer ID", style = MaterialTheme.typography.labelSmall)
                            Text(eng.engineerId, style = MaterialTheme.typography.bodyLarge)
                        }
                    }

                    ProfileSectionCard("Personal Details", "Verified Profile", listOf(
                        "Full Name" to eng.fullName.ifBlank { "Not available" },
                        "Engineer ID" to eng.engineerId.ifBlank { "Not available" },
                        "Date of Birth" to eng.dateOfBirth.ifBlank { "Not available" },
                        "Mobile Number" to eng.mobileNumber.ifBlank { "Not available" },
                        "Email Address" to eng.email.ifBlank { "Not available" }
                    ))

                    ProfileSectionCard("Professional Details", designation, listOf(
                        "Department Name" to eng.departmentName.ifBlank { "Not available" },
                        "Department ID" to eng.departmentId.ifBlank { "Not available" },
                        "State" to eng.state.ifBlank { "Not available" },
                        "District" to eng.district.ifBlank { "Not available" },
                        "Designation" to designation,
                        "Joining Date" to eng.joiningDate.ifBlank { "Not available" },
                        "Qualification" to eng.qualification.ifBlank { "Not available" }
                    ))
                }
            }
        }
    }
}

@Composable
private fun ProfileSectionCard(title: String, badge: String, rows: List<Pair<String, String>>) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text(title, style = MaterialTheme.typography.titleMedium)
                StatusPill(badge)
            }
            rows.forEach { (label, value) ->
                Text(label, style = MaterialTheme.typography.labelSmall)
                Text(value, style = MaterialTheme.typography.bodyLarge)
            }
        }
    }
}
