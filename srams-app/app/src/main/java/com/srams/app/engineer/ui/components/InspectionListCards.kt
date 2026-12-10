package com.srams.app.engineer.ui.components

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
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
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionAssignment
import com.srams.app.engineer.data.mock.InspectionSummary

@Composable
fun AssignmentCard(
    asgn: InspectionAssignment,
    onStart: (String, String?) -> Unit,
    onOpenDetail: (String) -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(asgn.assignmentId, style = MaterialTheme.typography.labelSmall)
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    StatusPill(asgn.status)
                    StatusPill(asgn.deadlineStatus)
                }
            }
            Text("${asgn.roadId} — ${asgn.roadName}", style = MaterialTheme.typography.titleMedium)
            Text(asgn.location, style = MaterialTheme.typography.bodyMedium)
            Text("Deadline: ${asgn.deadlineDisplay}", style = MaterialTheme.typography.labelSmall)
            if (asgn.status == "Pending") {
                Button(
                    onClick = { onStart(asgn.assignmentId, asgn.activeDraftId) },
                    modifier = Modifier.height(48.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary
                    )
                ) {
                    Text(
                        text = if (asgn.activeDraftId != null) "Resume Inspection" else "Start Inspection",
                        color = MaterialTheme.colorScheme.onPrimary
                    )
                }
            } else if (asgn.completedReportId != null) {
                OutlinedButton(
                    onClick = { onOpenDetail(asgn.completedReportId) },
                    modifier = Modifier.height(48.dp)
                ) {
                    Text("Detail")
                }
            }
        }
    }
}

@Composable
fun ReportCard(
    report: InspectionSummary,
    onContinueDraft: (String?, String) -> Unit,
    onOpenDetail: (String) -> Unit
) {
    val isDraft = report.status == "DRAFT"
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(report.inspectionId, style = MaterialTheme.typography.labelSmall)
                StatusPill(report.status)
            }
            Text(report.roadId, style = MaterialTheme.typography.titleMedium)
            Text(report.roadLocation, style = MaterialTheme.typography.bodyMedium)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("Photos: ${report.photoCount}/5", style = MaterialTheme.typography.labelSmall)
                report.recommendedPriority?.let { StatusPill(it) }
            }
            if (isDraft) {
                Button(
                    onClick = { onContinueDraft(report.assignmentId, report.inspectionId) },
                    modifier = Modifier.height(48.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary
                    )
                ) {
                    Text("Continue Draft", color = MaterialTheme.colorScheme.onPrimary)
                }
            } else {
                OutlinedButton(
                    onClick = { onOpenDetail(report.inspectionId) },
                    modifier = Modifier.height(48.dp)
                ) {
                    Text("Detail")
                }
            }
        }
    }
}
