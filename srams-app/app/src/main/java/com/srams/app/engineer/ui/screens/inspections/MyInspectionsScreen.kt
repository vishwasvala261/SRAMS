package com.srams.app.engineer.ui.screens.inspections

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.srams.app.engineer.data.mock.UiState
import com.srams.app.engineer.ui.components.AssignmentCard
import com.srams.app.engineer.ui.components.EmptyStateView
import com.srams.app.engineer.ui.components.ErrorStateView
import com.srams.app.engineer.ui.components.LoadingStateView
import com.srams.app.engineer.ui.components.ReportCard

// Website source: src/pages/engineer/MyInspections.jsx
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MyInspectionsScreen(
    onBack: () -> Unit,
    onUnauthorized: () -> Unit,
    onNewInspection: () -> Unit,
    onStartAssignment: (assignmentId: String, draftId: String?) -> Unit,
    onContinueDraft: (assignmentId: String?, draftId: String) -> Unit,
    onOpenDetail: (inspectionId: String) -> Unit,
    viewModel: MyInspectionsViewModel = viewModel()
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
                title = { Text("My Inspections") },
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
            // Website source: src/pages/engineer/MyInspections.jsx line 277
            is UiState.Loading -> LoadingStateView(
                loadingText = "Loading your inspection workspace...",
                modifier = Modifier.padding(padding)
            )
            is UiState.Empty -> Column(Modifier.padding(padding).padding(16.dp)) {
                EmptyStateView(state.title, state.message, "New Inspection", onNewInspection)
            }
            is UiState.Error -> Column(Modifier.padding(padding).padding(16.dp)) {
                ErrorStateView(state.message, onRetry = viewModel::loadData)
            }
            is UiState.Success -> {
                val data = state.data
                val q = data.searchQuery.trim().lowercase()
                val filteredAssignments = data.assignments.filter {
                    q.isEmpty() || listOfNotNull(it.assignmentId, it.roadId, it.roadName, it.location)
                        .any { v -> v.lowercase().contains(q) }
                }
                val filteredReports = data.inspections.filter {
                    val tabOk = when (data.activeTab) {
                        InspectionsTab.ALL -> true
                        InspectionsTab.DRAFT -> it.status == "DRAFT"
                        InspectionsTab.SUBMITTED -> it.status == "SUBMITTED"
                        InspectionsTab.ASSIGNMENTS -> false
                    }
                    tabOk && (q.isEmpty() || listOfNotNull(it.inspectionId, it.roadId, it.roadName, it.roadLocation)
                        .any { v -> v.lowercase().contains(q) })
                }

                LazyColumn(
                    modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    item {
                        Button(
                            onClick = onNewInspection,
                            modifier = Modifier.fillMaxWidth().height(48.dp),
                            colors = ButtonDefaults.buttonColors(
                                containerColor = MaterialTheme.colorScheme.primary,
                                contentColor = MaterialTheme.colorScheme.onPrimary
                            )
                        ) {
                            Text("New Inspection", color = MaterialTheme.colorScheme.onPrimary)
                        }
                    }
                    item {
                        val draftCount = data.inspections.count { it.status == "DRAFT" }
                        val submittedCount = data.inspections.count { it.status == "SUBMITTED" }
                        LazyRow(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            val tabs = listOf(
                                InspectionsTab.ASSIGNMENTS to "Assigned (${data.assignments.size})",
                                InspectionsTab.ALL to "All Reports (${data.inspections.size})",
                                InspectionsTab.DRAFT to "Drafts ($draftCount)",
                                InspectionsTab.SUBMITTED to "Submitted ($submittedCount)"
                            )
                            items(tabs, key = { it.first.name }) { (tab, label) ->
                                FilterChip(
                                    selected = data.activeTab == tab,
                                    onClick = { viewModel.onTabSelected(tab) },
                                    label = { Text(text = label, maxLines = 1, softWrap = false) }
                                )
                            }
                        }
                    }
                    item {
                        OutlinedTextField(
                            value = data.searchQuery,
                            onValueChange = viewModel::onSearchQueryChange,
                            placeholder = { Text("Search Inspection ID, Road ID, or Location...") },
                            leadingIcon = { Icon(Icons.Outlined.Search, contentDescription = null) },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }
                    if (data.activeTab == InspectionsTab.ASSIGNMENTS) {
                        if (filteredAssignments.isEmpty()) {
                            item {
                                EmptyStateView(
                                    title = "No scheduled inspections assigned",
                                    message = "Department inspections assigned to you by an administrator will appear here. You can still start an independent inspection anytime."
                                )
                            }
                        } else {
                            items(filteredAssignments, key = { it.assignmentId }) { asgn ->
                                AssignmentCard(asgn, onStartAssignment, onOpenDetail)
                            }
                        }
                    } else if (filteredReports.isEmpty()) {
                        item {
                            EmptyStateView(
                                title = "No inspections found",
                                message = "Start a scheduled or independent road inspection to record observations and photographs."
                            )
                        }
                    } else {
                        items(filteredReports, key = { it.inspectionId }) { report ->
                            ReportCard(report, onContinueDraft, onOpenDetail)
                        }
                    }
                }
            }
        }
    }
}
