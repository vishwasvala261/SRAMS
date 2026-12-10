package com.srams.app.engineer.ui.screens.detail

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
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
import androidx.compose.material3.OutlinedButton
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
import com.srams.app.engineer.data.mock.InspectionOptions
import com.srams.app.engineer.data.mock.UiState
import com.srams.app.engineer.ui.components.EmptyStateView
import com.srams.app.engineer.ui.components.ErrorStateView
import com.srams.app.engineer.ui.components.LoadingStateView
import com.srams.app.engineer.ui.components.StatusPill

// Website source: src/pages/engineer/EngineerInspectionDetail.jsx & src/components/inspections/InspectionDetailReport.jsx
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InspectionDetailScreen(
    inspectionId: String,
    onBack: () -> Unit,
    viewModel: InspectionDetailViewModel = viewModel()
) {
    LaunchedEffect(inspectionId) {
        viewModel.loadInspection(inspectionId)
    }

    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Inspection Report Details") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back to My Inspections")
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
            // Website source: src/components/inspections/InspectionDetailReport.jsx line 242
            is UiState.Loading -> LoadingStateView(
                loadingText = "Loading complete inspection report...",
                modifier = Modifier.padding(padding)
            )
            is UiState.Empty -> Column(Modifier.padding(padding).padding(16.dp)) {
                EmptyStateView("Inspection Report Unavailable", state.message, "Back to My Inspections", onBack)
            }
            // Website source: src/components/inspections/InspectionDetailReport.jsx lines 266-277
            is UiState.Error -> Column(
                modifier = Modifier.padding(padding).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                ErrorStateView(state.message, onRetry = { viewModel.loadInspection(inspectionId) })
                OutlinedButton(onClick = onBack, modifier = Modifier.fillMaxWidth().height(48.dp)) {
                    Text("Back to My Inspections")
                }
            }
            is UiState.Success -> {
                val record = state.data
                val isDraft = record.status == "DRAFT"
                val priorityMeta = InspectionOptions.PRIORITY_OPTIONS.find { it.value == record.recommendedPriority }
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(padding)
                        .padding(16.dp)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    OutlinedButton(onClick = onBack, modifier = Modifier.height(48.dp)) {
                        Text("Back to My Inspections")
                    }

                    // Website source: src/components/inspections/InspectionDetailReport.jsx lines 315-365
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = MaterialTheme.shapes.large,
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
                    ) {
                        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text("SRAMS Official Inspection Record", style = MaterialTheme.typography.labelSmall)
                                StatusPill(if (isDraft) "Draft" else "Submitted")
                            }
                            Text(
                                text = "${record.inspectionId} — ${record.roadId}${record.roadName?.let { " ($it)" } ?: ""}",
                                style = MaterialTheme.typography.titleLarge
                            )
                            Text(
                                text = "Recorded on ${record.inspectionDate} at ${record.inspectionTime} IST",
                                style = MaterialTheme.typography.bodyMedium
                            )
                            Text("Engineer Recommended Priority", style = MaterialTheme.typography.labelSmall)
                            StatusPill(priorityMeta?.title ?: record.recommendedPriority)
                        }
                    }

                    InspectionDetailSections(record)
                }
            }
        }
    }
}
