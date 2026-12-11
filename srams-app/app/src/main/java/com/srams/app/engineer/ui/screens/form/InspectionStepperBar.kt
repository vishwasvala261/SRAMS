package com.srams.app.engineer.ui.screens.form

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionOptions

// Website source: src/components/engineer/inspections/InspectionWizardStepper.jsx
@Composable
fun InspectionStepperBar(
    currentStepIndex: Int,
    onSelectStep: (Int) -> Unit
) {
    LazyRow(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        itemsIndexed(InspectionOptions.WIZARD_STEPS) { index, step ->
            FilterChip(
                selected = index == currentStepIndex,
                onClick = { onSelectStep(index) },
                label = {
                    Text(
                        text = "${step.id}. ${step.shortLabel}",
                        maxLines = 1,
                        softWrap = false
                    )
                }
            )
        }
    }
}

// Website source: src/pages/engineer/NewInspection.jsx lines 1476-1539
@Composable
fun InspectionWizardFooter(
    currentStepIndex: Int,
    onBack: () -> Unit,
    onSaveDraft: () -> Unit,
    onNext: () -> Unit
) {
    val isLastStep = currentStepIndex == InspectionOptions.WIZARD_STEPS.lastIndex
    Surface(tonalElevation = 2.dp, color = MaterialTheme.colorScheme.surface) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            if (currentStepIndex > 0) {
                OutlinedButton(
                    onClick = onBack,
                    modifier = Modifier.height(48.dp)
                ) {
                    Text("Back")
                }
            }
            TextButton(
                onClick = onSaveDraft,
                modifier = Modifier.height(48.dp)
            ) {
                Text("Save Draft")
            }
            if (!isLastStep) {
                Button(
                    onClick = onNext,
                    modifier = Modifier.weight(1f).height(48.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary
                    )
                ) {
                    Text("Next", color = MaterialTheme.colorScheme.onPrimary)
                }
            }
        }
    }
}
