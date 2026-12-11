package com.srams.app.engineer.ui.components

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.EngineerNotification
import com.srams.app.engineer.data.mock.EngineerProfile
import com.srams.app.engineer.data.mock.InspectionAssignment
import com.srams.app.engineer.data.mock.RecentActivityItem

@Composable
fun WelcomeBannerCard(profile: EngineerProfile, onProfileClick: () -> Unit) {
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
                StatusPill(label = profile.designation)
                Text(text = profile.engineerId, style = MaterialTheme.typography.labelSmall)
            }
            Text(text = "Welcome, ${profile.fullName}", style = MaterialTheme.typography.titleLarge)
            Text(
                text = "${profile.departmentName} • ${profile.district}, ${profile.state}",
                style = MaterialTheme.typography.bodyMedium
            )
            OutlinedButton(onClick = onProfileClick, modifier = Modifier.height(48.dp)) {
                Text("My Profile")
            }
        }
    }
}

@Composable
fun WorkOverviewGrid(
    assignedCount: Int,
    pendingCount: Int,
    submittedCount: Int
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(text = "Work Overview", style = MaterialTheme.typography.titleMedium)
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            OverviewStatCard("Assigned Inspections", assignedCount.toString(), null, Modifier.weight(1f))
            OverviewStatCard("Pending Inspections", pendingCount.toString(), null, Modifier.weight(1f))
        }
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            OverviewStatCard("Submitted Reports", submittedCount.toString(), null, Modifier.weight(1f))
            OverviewStatCard("Active Maintenance", "—", "No active tasks assigned", Modifier.weight(1f))
        }
    }
}

@Composable
private fun OverviewStatCard(
    title: String,
    value: String,
    emptyHint: String?,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier,
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(text = title, style = MaterialTheme.typography.labelSmall)
            Text(text = value, style = MaterialTheme.typography.headlineMedium, color = MaterialTheme.colorScheme.primary)
            if (emptyHint != null) {
                Text(text = emptyHint, style = MaterialTheme.typography.labelSmall)
            }
        }
    }
}

@Composable
fun QuickActionsRow(onNewInspection: () -> Unit, onMyInspections: () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(text = "Quick Actions", style = MaterialTheme.typography.titleMedium)
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Button(
                onClick = onNewInspection,
                modifier = Modifier.weight(1f).height(48.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary
                )
            ) {
                Text("New Inspection", color = MaterialTheme.colorScheme.onPrimary)
            }
            OutlinedButton(
                onClick = onMyInspections,
                modifier = Modifier.weight(1f).height(48.dp)
            ) {
                Text("My Inspections")
            }
        }
    }
}

@Composable
fun UpcomingInspectionCard(
    item: InspectionAssignment,
    onStart: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(text = "${item.roadId} — ${item.roadName}", style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                StatusPill(label = item.deadlineStatus)
            }
            Text(text = item.location, style = MaterialTheme.typography.bodyMedium)
            Text(text = "Deadline: ${item.deadlineDisplay}", style = MaterialTheme.typography.labelSmall)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                StatusPill(label = item.status)
                Spacer(Modifier.weight(1f))
                Button(
                    onClick = onStart,
                    modifier = Modifier.height(48.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary
                    )
                ) {
                    Text(
                        text = if (item.activeDraftId != null) "Resume Inspection" else "Start Inspection",
                        color = MaterialTheme.colorScheme.onPrimary
                    )
                }
            }
        }
    }
}

@Composable
fun PreviewSectionCard(
    title: String,
    emptyMessage: String,
    items: List<Pair<String, String>>,
    onViewAll: (() -> Unit)? = null
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(text = title, style = MaterialTheme.typography.titleMedium)
                if (onViewAll != null) {
                    TextButton(onClick = onViewAll) { Text("View All") }
                }
            }
            if (items.isEmpty()) {
                Text(text = emptyMessage, style = MaterialTheme.typography.bodyMedium)
            } else {
                items.take(4).forEach { (itemTitle, subtitle) ->
                    Spacer(Modifier.height(2.dp))
                    Text(text = itemTitle, style = MaterialTheme.typography.labelLarge)
                    Text(text = subtitle, style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
    }
}
