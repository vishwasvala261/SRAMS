package com.srams.app.engineer.ui.screens.detail

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionDetailRecord
import com.srams.app.engineer.data.mock.InspectionOptions
import com.srams.app.engineer.ui.components.StatusPill

// Website source: src/components/inspections/InspectionDetailReport.jsx lines 170-210
@Composable
fun DetailSectionCard(
    tag: String,
    title: String,
    content: @Composable ColumnScope.() -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(text = tag, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary)
            Text(text = title, style = MaterialTheme.typography.titleMedium)
            content()
        }
    }
}

@Composable
fun DetailField(label: String, value: String) {
    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Text(text = label, style = MaterialTheme.typography.labelSmall)
        Text(text = value, style = MaterialTheme.typography.bodyMedium)
    }
}

// Website source: src/components/inspections/InspectionDetailReport.jsx lines 369-688
@Composable
fun InspectionDetailSections(record: InspectionDetailRecord) {
    val isDraft = record.status == "DRAFT"
    val priorityMeta = InspectionOptions.PRIORITY_OPTIONS.find { it.value == record.recommendedPriority }

    DetailSectionCard("Section A", "Inspection Information") {
        DetailField("Inspection ID", record.inspectionId)
        DetailField("Inspection Status", if (isDraft) "Draft" else "Submitted")
        DetailField("Inspection Date & Time", "${record.inspectionDate} at ${record.inspectionTime} IST")
        DetailField("Submitted Timestamp", record.submittedAt ?: "Not yet submitted")
        DetailField("Civil Engineer", "${record.engineerName} (${record.engineerId})")
        DetailField("Department", "${record.departmentName} (${record.departmentId})")
    }

    DetailSectionCard("Section B", "Road Information") {
        DetailField("Road ID", record.roadId.ifBlank { "Not specified" })
        DetailField("Road Name", record.roadName ?: "Not specified")
        DetailField("Road Location", record.roadLocation.ifBlank { "Not specified" })
        record.additionalLocationDetails?.let { DetailField("Additional Location Details", it) }
    }

    DetailPhotoSection(photos = record.photographs)

    DetailSectionCard("Section D", "Damage Assessment") {
        DetailField("Damage Present", if (record.isDamagePresent) "Yes — Damage Observed" else "No — Intact Surface")
        DetailField("Overall Severity", if (record.isDamagePresent) record.damageSeverity ?: "Not specified" else "Not Applicable")
        DetailField("Selected Damage Types", if (record.isDamagePresent && record.damageTypes.isNotEmpty()) record.damageTypes.joinToString(", ") else if (record.isDamagePresent) "None selected" else "Not Applicable")
        if (!record.otherDamageType.isNullOrBlank() || record.damageTypes.contains("Other")) {
            DetailField("Other Damage Description", record.otherDamageType ?: "Not specified")
        }
        DetailField("Damage Remarks", record.damageRemarks ?: "No remarks provided.")
    }

    DetailSectionCard("Section E", "Safety Assessment") {
        DetailField("Safety Status", record.safetyCondition.ifBlank { "Not specified" })
        DetailField("Selected Safety Hazards", if (record.safetyCondition == "Unsafe" && record.safetyHazards.isNotEmpty()) record.safetyHazards.joinToString(", ") else if (record.safetyCondition == "Safe") "No active hazards reported" else "None selected")
        if (!record.otherSafetyHazard.isNullOrBlank() || record.safetyHazards.contains("Other")) {
            DetailField("Other Hazard Description", record.otherSafetyHazard ?: "Not specified")
        }
        DetailField("Safety Remarks", record.safetyRemarks ?: "No remarks provided.")
    }

    DetailSectionCard("Section F", "Maintenance Planning") {
        DetailField("Proposed Maintenance Action", record.proposedMaintenanceAction.ifBlank { "Not specified" })
        DetailField("Proposed Maintenance Deadline", if (record.proposedMaintenanceAction == "No Maintenance Required") "Not Applicable" else record.proposedMaintenanceDeadline ?: "Not specified")
        if (!record.otherMaintenanceAction.isNullOrBlank() || record.proposedMaintenanceAction == "Other (Specify)") {
            DetailField("Other Maintenance Description", record.otherMaintenanceAction ?: "Not specified")
        }
        DetailField("Maintenance Remarks", record.maintenanceRemarks ?: "No remarks provided.")
    }

    DetailSectionCard("Section G", "Recommended Priority") {
        Text("Engineer-Recommended Priority", style = MaterialTheme.typography.labelSmall)
        StatusPill(label = priorityMeta?.title ?: record.recommendedPriority)
        priorityMeta?.let { Text(it.description, style = MaterialTheme.typography.bodyMedium) }
        DetailField("Priority Justification", record.priorityJustification.ifBlank { "No justification provided." })
    }

    if (!record.assignmentId.isNullOrBlank()) {
        DetailSectionCard("Section H", "Assignment Information") {
            DetailField("Assignment ID", record.assignmentId)
        }
    }
}
