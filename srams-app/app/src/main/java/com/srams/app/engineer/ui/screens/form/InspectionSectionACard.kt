package com.srams.app.engineer.ui.screens.form

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionFormState

// Website source: src/pages/engineer/NewInspection.jsx lines 814-874
@Composable
fun InspectionSectionACard(state: InspectionFormState) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(
                text = "Auto-Populated System Record",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary
            )
            Text(
                text = "Inspection date, time, and department credentials are automatically anchored to your authenticated engineer session.",
                style = MaterialTheme.typography.bodyMedium
            )
            ReadOnlyField("Inspection Date", state.inspectionDate.ifBlank { "—" })
            ReadOnlyField("Inspection Time", state.inspectionTime.ifBlank { "—" })
            ReadOnlyField("Engineer Name", state.engineerName.ifBlank { "—" })
            ReadOnlyField("Engineer ID", state.engineerId.ifBlank { "—" })
            ReadOnlyField("Assigned Department", state.departmentName.ifBlank { "—" })
        }
    }
}

@Composable
private fun ReadOnlyField(label: String, value: String) {
    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Text(text = label, style = MaterialTheme.typography.labelSmall)
        Text(text = value, style = MaterialTheme.typography.bodyLarge)
    }
}
