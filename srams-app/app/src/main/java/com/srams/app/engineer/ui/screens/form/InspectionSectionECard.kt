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
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionFormState
import com.srams.app.engineer.data.mock.InspectionOptions

// Website source: src/pages/engineer/NewInspection.jsx lines 1148-1278
@Composable
fun InspectionSectionECard(
    state: InspectionFormState,
    onSafetyConditionChange: (String) -> Unit,
    onToggleHazard: (String) -> Unit,
    onOtherHazardChange: (String) -> Unit,
    onRemarksChange: (String) -> Unit
) {
    val isUnsafe = state.safetyCondition == "Unsafe"
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Road Safety Condition *", style = MaterialTheme.typography.titleMedium)

            InspectionOptions.SAFETY_CONDITION_OPTIONS.forEach { cond ->
                val selected = state.safetyCondition == cond
                val sub = if (cond == "Unsafe") {
                    "Active hazards threaten road users (hazards & remarks mandatory)"
                } else {
                    "No immediate road user safety hazards observed"
                }
                Card(
                    modifier = Modifier.fillMaxWidth().clickable { onSafetyConditionChange(cond) },
                    border = BorderStroke(
                        1.dp,
                        if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
                    ),
                    colors = CardDefaults.cardColors(
                        containerColor = if (selected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface
                    )
                ) {
                    Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        RadioButton(selected = selected, onClick = { onSafetyConditionChange(cond) })
                        Column {
                            Text(cond, style = MaterialTheme.typography.labelLarge)
                            Text(sub, style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }
            }
            state.fieldErrors["safety_condition"]?.let {
                Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
            }

            if (isUnsafe) {
                Text("Safety Hazards Observed (Select all applicable) *", style = MaterialTheme.typography.titleMedium)
                InspectionOptions.SAFETY_HAZARD_OPTIONS.forEach { hazard ->
                    Row(
                        modifier = Modifier.fillMaxWidth().clickable { onToggleHazard(hazard) },
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Checkbox(checked = state.safetyHazards.contains(hazard), onCheckedChange = { onToggleHazard(hazard) })
                        Text(hazard, style = MaterialTheme.typography.bodyLarge)
                    }
                }
                state.fieldErrors["safety_hazards"]?.let {
                    Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
                }

                if (state.safetyHazards.contains("Other")) {
                    OutlinedTextField(
                        value = state.otherSafetyHazard,
                        onValueChange = { if (it.length <= 150) onOtherHazardChange(it) },
                        label = { Text("Specify Other Safety Hazard *") },
                        placeholder = { Text("Describe observed safety hazard") },
                        isError = state.fieldErrors.containsKey("other_safety_hazard"),
                        supportingText = state.fieldErrors["other_safety_hazard"]?.let { m -> { Text(m) } },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                }
            }

            OutlinedTextField(
                value = state.safetyRemarks,
                onValueChange = { if (it.length <= 2000) onRemarksChange(it) },
                label = {
                    Text(if (isUnsafe) "Safety Remarks * (Required when Unsafe)" else "Safety Remarks (Optional)")
                },
                placeholder = {
                    Text(
                        if (isUnsafe) "Explain traffic exposure, immediate risks, and cautionary signage needs"
                        else "Optional safety observations"
                    )
                },
                isError = state.fieldErrors.containsKey("safety_remarks"),
                supportingText = state.fieldErrors["safety_remarks"]?.let { m -> { Text(m) } },
                minLines = 3,
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}
