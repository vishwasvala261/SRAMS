package com.srams.app.engineer.ui.screens.inspections

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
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
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.srams.app.engineer.data.mock.InspectionAssignment
import com.srams.app.engineer.data.mock.UiState
import com.srams.app.engineer.ui.components.EmptyStateView
import com.srams.app.engineer.ui.components.ErrorStateView
import com.srams.app.engineer.ui.components.LoadingStateView
import com.srams.app.engineer.ui.components.StatusPill

private fun displayStatus(item: InspectionAssignment): String = when {
    item.status == "Completed" -> "Completed"
    item.activeDraftId != null || item.startedAt != null -> "In Progress"
    else -> "Pending"
}

// Website source: src/pages/engineer/MyScheduledInspections.jsx
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MyScheduledInspectionsScreen(
    onBack: () -> Unit,
    onStartInspection: (assignmentId: String, draftId: String?) -> Unit,
    onStartIndependent: () -> Unit,
    onOpenDetail: (inspectionId: String) -> Unit,
    viewModel: MyScheduledInspectionsViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("My Scheduled Inspections") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    IconButton(onClick = viewModel::loadScheduled) {
                        Icon(Icons.Outlined.Refresh, contentDescription = "Refresh")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    titleContentColor = MaterialTheme.colorScheme.onPrimary,
                    navigationIconContentColor = MaterialTheme.colorScheme.onPrimary,
                    actionIconContentColor = MaterialTheme.colorScheme.onPrimary
                )
            )
        }
    ) { padding ->
        when (val state = uiState) {
            // Website source: src/pages/engineer/MyScheduledInspections.jsx line 117
            is UiState.Loading -> LoadingStateView(
                loadingText = "Loading your scheduled inspections...",
                modifier = Modifier.padding(padding)
            )
            is UiState.Empty -> Column(Modifier.padding(padding).padding(16.dp)) {
                EmptyStateView(
                    title = state.title,
                    message = state.message,
                    actionLabel = "Start Independent Inspection",
                    onAction = onStartIndependent
                )
            }
            is UiState.Error -> Column(Modifier.padding(padding).padding(16.dp)) {
                ErrorStateView(state.message, onRetry = viewModel::loadScheduled)
            }
            is UiState.Success -> {
                LazyColumn(
                    modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    items(state.data, key = { it.assignmentId }) { item ->
                        ScheduledAssignmentRow(item, onStartInspection, onOpenDetail)
                    }
                }
            }
        }
    }
}

@Composable
private fun ScheduledAssignmentRow(
    item: InspectionAssignment,
    onStartInspection: (String, String?) -> Unit,
    onOpenDetail: (String) -> Unit
) {
    val inspStatus = displayStatus(item)
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(item.assignmentId, style = MaterialTheme.typography.labelSmall)
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    StatusPill(inspStatus)
                    StatusPill(item.deadlineStatus)
                }
            }
            Text("${item.roadId} — ${item.roadName}", style = MaterialTheme.typography.titleMedium)
            Text(item.location, style = MaterialTheme.typography.bodyMedium)
            Text("Deadline: ${item.deadlineDisplay}", style = MaterialTheme.typography.labelSmall)

            if (item.status == "Pending") {
                Button(
                    onClick = { onStartInspection(item.assignmentId, item.activeDraftId) },
                    modifier = Modifier.height(48.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary
                    )
                ) {
                    Text("Start Inspection", color = MaterialTheme.colorScheme.onPrimary)
                }
            } else if (item.completedReportId != null) {
                OutlinedButton(
                    onClick = { onOpenDetail(item.completedReportId) },
                    modifier = Modifier.height(48.dp)
                ) {
                    Text("Detail")
                }
            }
        }
    }
}
