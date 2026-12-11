package com.srams.app.citizen.ui.screens.home

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AddCircleOutline
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.citizen.data.mock.ComplaintStatus
import com.srams.app.citizen.data.mock.SampleData
import com.srams.app.citizen.navigation.Routes
import com.srams.app.citizen.ui.components.EmptyState
import com.srams.app.citizen.ui.components.ErrorState
import com.srams.app.citizen.ui.components.LoadingState
import com.srams.app.citizen.ui.components.PrimaryButton
import com.srams.app.citizen.ui.components.ReportCard
import com.srams.app.citizen.ui.components.ScreenDebugState
import com.srams.app.citizen.ui.components.SramsBottomBar

@Composable
fun HomeScreen(
    onStartReport: () -> Unit,
    onComplaintClick: (String) -> Unit,
    onBottomNavigate: (String) -> Unit,
    initialState: ScreenDebugState = ScreenDebugState.CONTENT
) {
    var uiState by rememberSaveable { mutableStateOf(initialState) }
    val recentComplaints = SampleData.complaints.take(3)
    val inProgressCount = SampleData.complaints.count {
        it.status != ComplaintStatus.RESOLVED && it.status != ComplaintStatus.CLOSED
    }
    val resolvedCount = SampleData.complaints.count { it.status == ComplaintStatus.RESOLVED }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        bottomBar = { SramsBottomBar(currentRoute = Routes.HOME, onNavigate = onBottomNavigate) }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
            contentPadding = PaddingValues(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            item {
                Text(
                    text = "Hello, ${SampleData.citizenProfile.name}",
                    style = MaterialTheme.typography.headlineMedium,
                    color = MaterialTheme.colorScheme.onBackground
                )
                Text(
                    text = "Help keep your neighbourhood roads safe.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            item {
                ReportRoadProblemCard(onStartReport = onStartReport)
            }
            when (uiState) {
                ScreenDebugState.LOADING -> item { LoadingState("Loading your recent road reports...") }
                ScreenDebugState.ERROR -> item {
                    ErrorState(onRetry = { uiState = ScreenDebugState.CONTENT })
                }
                ScreenDebugState.EMPTY -> item {
                    EmptyState(
                        title = "No reports yet",
                        message = "When you report a damaged road, its progress will appear here.",
                        actionLabel = "Report a Road Problem",
                        onAction = onStartReport
                    )
                }
                ScreenDebugState.CONTENT -> {
                    item {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(12.dp)
                        ) {
                            StatusCountBox("Total", SampleData.complaints.size, Modifier.weight(1f))
                            StatusCountBox("Active", inProgressCount, Modifier.weight(1f))
                            StatusCountBox("Resolved", resolvedCount, Modifier.weight(1f))
                        }
                    }
                    item {
                        Text(
                            text = "Recent complaints",
                            style = MaterialTheme.typography.titleLarge,
                            color = MaterialTheme.colorScheme.onBackground
                        )
                    }
                    items(recentComplaints, key = { it.id }) { item ->
                        ReportCard(
                            complaint = item,
                            onClick = { onComplaintClick(item.id) }
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ReportRoadProblemCard(onStartReport: () -> Unit) {
    Card(
        shape = MaterialTheme.shapes.large,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primary)
    ) {
        Column(modifier = Modifier.padding(20.dp)) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Icon(
                    imageVector = Icons.Rounded.AddCircleOutline,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.secondary,
                    modifier = Modifier.size(32.dp)
                )
                Text(
                    text = "Report a Road Problem",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onPrimary
                )
            }
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = "Take up to 3 photos, describe the issue, and pin the road location.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.9f)
            )
            Spacer(modifier = Modifier.height(16.dp))
            PrimaryButton(
                text = "Start a new report",
                onClick = onStartReport,
                useAccent = true
            )
        }
    }
}

@Composable
private fun StatusCountBox(label: String, count: Int, modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier,
        shape = MaterialTheme.shapes.medium,
        color = MaterialTheme.colorScheme.surface
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = count.toString(),
                style = MaterialTheme.typography.headlineMedium,
                color = MaterialTheme.colorScheme.primary
            )
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}
