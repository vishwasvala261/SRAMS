package com.srams.app.engineer.ui.screens.dashboard

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.srams.app.engineer.data.mock.UiState
import com.srams.app.engineer.ui.components.EmptyStateView
import com.srams.app.engineer.ui.components.ErrorStateView
import com.srams.app.engineer.ui.components.LoadingStateView
import com.srams.app.engineer.ui.components.PreviewSectionCard
import com.srams.app.engineer.ui.components.QuickActionsRow
import com.srams.app.engineer.ui.components.UpcomingInspectionCard
import com.srams.app.engineer.ui.components.WelcomeBannerCard
import com.srams.app.engineer.ui.components.WorkOverviewGrid

// Website source: src/pages/engineer/EngineerDashboard.jsx
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EngineerDashboardScreen(
    onUnauthorized: () -> Unit,
    onOpenProfile: () -> Unit,
    onOpenNewInspection: () -> Unit,
    onOpenMyInspections: () -> Unit,
    onStartAssignment: (assignmentId: String, draftId: String?) -> Unit,
    onOpenNotifications: () -> Unit,
    viewModel: EngineerDashboardViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val unauthorized by viewModel.unauthorized.collectAsStateWithLifecycle()
    val lifecycleOwner = LocalLifecycleOwner.current
    var hasResumedOnce by remember { mutableStateOf(false) }

    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                if (hasResumedOnce) {
                    viewModel.refresh()
                } else {
                    hasResumedOnce = true
                }
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    LaunchedEffect(unauthorized) {
        if (unauthorized) onUnauthorized()
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Engineer Home Dashboard") },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    titleContentColor = MaterialTheme.colorScheme.onPrimary
                )
            )
        }
    ) { padding ->
        when (val state = uiState) {
            // Website has no dashboard loading text. (src/pages/engineer/EngineerDashboard.jsx)
            is UiState.Loading -> LoadingStateView(loadingText = null, modifier = Modifier.padding(padding))
            is UiState.Empty -> Column(Modifier.padding(padding).padding(16.dp)) {
                EmptyStateView(state.title, state.message)
            }
            is UiState.Error -> Column(Modifier.padding(padding).padding(16.dp)) {
                ErrorStateView(state.message, onRetry = viewModel::loadDashboard)
            }
            is UiState.Success -> {
                val data = state.data
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(padding)
                        .padding(horizontal = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    item { WelcomeBannerCard(data.profile, onProfileClick = onOpenProfile) }
                    item {
                        WorkOverviewGrid(
                            assignedCount = data.assignedCount,
                            pendingCount = data.pendingCount,
                            submittedCount = data.submittedCount
                        )
                    }
                    item {
                        QuickActionsRow(
                            onNewInspection = onOpenNewInspection,
                            onMyInspections = onOpenMyInspections
                        )
                    }
                    item {
                        Text(
                            text = "Upcoming & Pending Inspections",
                            style = MaterialTheme.typography.titleMedium
                        )
                    }
                    if (data.upcomingInspections.isEmpty()) {
                        item {
                            EmptyStateView(
                                title = "No upcoming or pending inspections",
                                message = "Scheduled road inspections assigned by your department will appear here."
                            )
                        }
                    } else {
                        items(data.upcomingInspections, key = { it.assignmentId }) { item ->
                            UpcomingInspectionCard(
                                item = item,
                                onStart = { onStartAssignment(item.assignmentId, item.activeDraftId) }
                            )
                        }
                    }
                    item {
                        PreviewSectionCard(
                            title = "Recent Activity",
                            emptyMessage = "No recent activity",
                            items = data.recentActivities.map { it.title to "${it.detail} (${it.timestamp})" }
                        )
                    }
                    item {
                        PreviewSectionCard(
                            title = "Notifications",
                            emptyMessage = "No notifications",
                            items = data.notifications.take(4).map { it.title to "${it.message} (${it.timestamp})" },
                            onViewAll = onOpenNotifications
                        )
                    }
                }
            }
        }
    }
}
