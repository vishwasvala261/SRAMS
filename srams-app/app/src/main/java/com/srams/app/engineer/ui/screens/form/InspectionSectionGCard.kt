package com.srams.app.engineer.ui.screens.form

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionFormState
import com.srams.app.engineer.data.mock.InspectionOptions

// Website source: src/pages/engineer/NewInspection.jsx lines 1375-1460
@Composable
fun InspectionSectionGCard(
    state: InspectionFormState,
    onPriorityChange: (String) -> Unit,
    onJustificationChange: (String) -> Unit
) {
    // TODO: Attention requirement: pending confirmation from website team.
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(
                text = "This selection records your engineer-recommended priority. Final SRAMS system priority is computed separately during departmental assessment.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.primary
            )

            Text("Recommended Priority *", style = MaterialTheme.typography.titleMedium)

            InspectionOptions.PRIORITY_OPTIONS.forEach { opt ->
                val selected = state.recommendedPriority == opt.value
                val bg = Color(opt.bgHex)
                val fg = Color(opt.fgHex)
                Card(
                    modifier = Modifier.fillMaxWidth().clickable { onPriorityChange(opt.value) },
                    border = BorderStroke(if (selected) 2.dp else 1.dp, if (selected) fg else MaterialTheme.colorScheme.outline),
                    colors = CardDefaults.cardColors(containerColor = bg)
                ) {
                    Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        RadioButton(selected = selected, onClick = { onPriorityChange(opt.value) })
                        Column {
                            Text(opt.title, style = MaterialTheme.typography.labelLarge, color = fg)
                            Text(opt.description, style = MaterialTheme.typography.bodyMedium, color = fg)
                        }
                    }
                }
            }

            state.fieldErrors["recommended_priority"]?.let {
                Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
            }

            OutlinedTextField(
                value = state.priorityJustification,
                onValueChange = { if (it.length <= 2000) onJustificationChange(it) },
                label = { Text("Priority Justification *") },
                placeholder = { Text("Explain traffic volume, structural risk, safety impact, or urgency factors justifying this priority") },
                isError = state.fieldErrors.containsKey("priority_justification"),
                supportingText = state.fieldErrors["priority_justification"]?.let { m -> { Text(m) } },
                minLines = 3,
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}
