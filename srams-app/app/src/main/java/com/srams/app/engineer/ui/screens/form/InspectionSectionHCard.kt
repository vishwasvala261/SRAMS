package com.srams.app.engineer.ui.screens.form

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionFormState

// Website source: src/components/engineer/inspections/InspectionReviewScreen.jsx & NewInspection.jsx lines 1504-1584
@Composable
fun InspectionSectionHCard(
    state: InspectionFormState,
    onSubmitClick: () -> Unit,
    onDismissConfirm: () -> Unit,
    onConfirmSubmit: () -> Unit,
    onDoneSuccess: () -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        // Website source: src/components/engineer/inspections/InspectionReviewScreen.jsx lines 63-93
        ReviewSummaryCard("Section A — Inspection Information", listOf(
            "Inspection Date & Time" to "${state.inspectionDate} ${state.inspectionTime}",
            "Civil Engineer" to "${state.engineerName} (${state.engineerId})",
            "Department" to state.departmentName
        ))
        ReviewSummaryCard("B. Road Information", listOf(
            "Road ID" to state.roadId,
            "Road Name" to state.roadName.ifBlank { "—" },
            "Road Location" to state.roadLocation
        ))
        ReviewSummaryCard("C. Photographic Evidence", listOf(
            "Photographs" to "${state.photographs.size} uploaded"
        ))
        ReviewSummaryCard("D. Damage Assessment", listOf(
            "Is Damage Present" to when (state.isDamagePresent) {
                true -> "Yes — Damage Observed"
                false -> "No — Intact Surface"
                null -> "Not selected"
            },
            "Damage Types" to state.damageTypes.joinToString(", ").ifBlank { "None" },
            "Damage Severity" to state.damageSeverity.ifBlank { "Not selected" }
        ))
        ReviewSummaryCard("E. Safety Assessment", listOf(
            "Safety Condition" to state.safetyCondition.ifBlank { "Not selected" },
            "Safety Hazards" to state.safetyHazards.joinToString(", ").ifBlank { "None" },
            "Safety Remarks" to state.safetyRemarks.ifBlank { "None" }
        ))
        ReviewSummaryCard("F. Maintenance Planning", listOf(
            "Proposed Maintenance Action" to state.proposedMaintenanceAction.ifBlank { "Not selected" },
            "Proposed Maintenance Deadline" to if (state.proposedMaintenanceAction == "No Maintenance Required") "Not Required" else state.proposedMaintenanceDeadline.ifBlank { "Not set" }
        ))
        ReviewSummaryCard("G. Recommended Priority & Urgency", listOf(
            "Recommended Priority" to state.recommendedPriority.ifBlank { "Not selected" },
            "Priority Justification" to state.priorityJustification.ifBlank { "Not entered" }
        ))

        Button(
            onClick = onSubmitClick,
            modifier = Modifier.fillMaxWidth().height(48.dp),
            colors = ButtonDefaults.buttonColors(
                containerColor = MaterialTheme.colorScheme.primary,
                contentColor = MaterialTheme.colorScheme.onPrimary
            )
        ) {
            Text("Submit Inspection", color = MaterialTheme.colorScheme.onPrimary)
        }
    }

    if (state.showSubmitConfirm) {
        AlertDialog(
            onDismissRequest = onDismissConfirm,
            title = { Text("Confirm Inspection Submission") },
            text = {
                Text(
                    "You are about to submit inspection record ${state.roadId.ifBlank { "for this road" }} with ${state.photographs.size} attached photographs. Once submitted, this record can no longer be edited as a draft."
                )
            },
            confirmButton = {
                Button(
                    onClick = onConfirmSubmit,
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary
                    )
                ) { Text("Confirm & Submit", color = MaterialTheme.colorScheme.onPrimary) }
            },
            dismissButton = {
                TextButton(onClick = onDismissConfirm) { Text("Cancel") }
            }
        )
    }

    state.submittedInspectionId?.let { inspId ->
        AlertDialog(
            onDismissRequest = onDoneSuccess,
            title = { Text("Inspection Submitted Successfully") },
            text = {
                Text("Inspection ID: $inspId\nRoad ID: ${state.roadId}\nStatus: Submitted")
            },
            // Website source: src/components/engineer/inspections/InspectionSubmissionSuccess.jsx
            confirmButton = {
                OutlinedButton(onClick = onDoneSuccess) { Text("View My Inspections") }
            }
        )
    }
}

@Composable
private fun ReviewSummaryCard(title: String, rows: List<Pair<String, String>>) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
            rows.forEach { (label, value) ->
                Text(label, style = MaterialTheme.typography.labelSmall)
                Text(value, style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}
