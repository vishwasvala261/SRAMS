package com.srams.app.engineer.ui.screens.form

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.srams.app.engineer.data.mock.InspectionOptions

// Website source: src/pages/engineer/NewInspection.jsx
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InspectionFormScreen(
    assignmentId: String?,
    draftId: String?,
    onBack: () -> Unit,
    onUnauthorized: () -> Unit = {},
    viewModel: InspectionFormViewModel = viewModel()
) {
    LaunchedEffect(assignmentId, draftId) {
        viewModel.initForm(assignmentId, draftId)
    }

    val unauthorized by viewModel.unauthorized.collectAsStateWithLifecycle()
    LaunchedEffect(unauthorized) {
        if (unauthorized) onUnauthorized()
    }

    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val currentStep = InspectionOptions.WIZARD_STEPS[state.currentStepIndex]
    val screenTitle = if (state.isAssignedMode) "Scheduled Road Inspection" else "Independent Road Inspection"

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text(screenTitle) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    titleContentColor = MaterialTheme.colorScheme.onPrimary,
                    navigationIconContentColor = MaterialTheme.colorScheme.onPrimary
                )
            )
        },
        bottomBar = {
            InspectionWizardFooter(
                currentStepIndex = state.currentStepIndex,
                onBack = viewModel::onBackStep,
                onSaveDraft = viewModel::onSaveDraft,
                onNext = viewModel::onNextStep
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            InspectionStepperBar(
                currentStepIndex = state.currentStepIndex,
                onSelectStep = viewModel::onJumpToStep
            )

            state.bannerMessage?.let { msg ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(
                        containerColor = if (state.bannerIsError) {
                            MaterialTheme.colorScheme.errorContainer
                        } else {
                            MaterialTheme.colorScheme.primaryContainer
                        }
                    )
                ) {
                    Text(
                        text = msg,
                        modifier = Modifier.padding(12.dp),
                        color = if (state.bannerIsError) {
                            MaterialTheme.colorScheme.error
                        } else {
                            MaterialTheme.colorScheme.onPrimaryContainer
                        }
                    )
                }
            }

            // Website source: src/pages/engineer/NewInspection.jsx lines 803-809
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = "Section ${currentStep.id} • Step ${currentStep.number} of ${InspectionOptions.WIZARD_STEPS.size}",
                    style = MaterialTheme.typography.labelSmall
                )
                Text(text = currentStep.title, style = MaterialTheme.typography.titleLarge)
                Text(text = currentStep.subtitle, style = MaterialTheme.typography.bodyMedium)
            }

            when (currentStep.id) {
                "A" -> InspectionSectionACard(state)
                "B" -> InspectionSectionBCard(
                    state = state,
                    onRoadIdChange = viewModel::updateRoadId,
                    onRoadNameChange = viewModel::updateRoadName,
                    onRoadLocationChange = viewModel::updateRoadLocation,
                    onAdditionalLocationChange = viewModel::updateAdditionalLocation
                )
                "C" -> InspectionSectionCCard(
                    state = state,
                    onPhotoAdded = viewModel::addProcessedPhoto,
                    onPhotoError = viewModel::setPhotoError,
                    onRemovePhoto = viewModel::removePhoto
                )
                "D" -> InspectionSectionDCard(
                    state = state,
                    onDamagePresentChange = viewModel::setDamagePresent,
                    onToggleDamageType = viewModel::toggleDamageType,
                    onOtherDamageChange = viewModel::updateOtherDamageType,
                    onSeverityChange = viewModel::updateDamageSeverity,
                    onRemarksChange = viewModel::updateDamageRemarks
                )
                "E" -> InspectionSectionECard(
                    state = state,
                    onSafetyConditionChange = viewModel::setSafetyCondition,
                    onToggleHazard = viewModel::toggleSafetyHazard,
                    onOtherHazardChange = viewModel::updateOtherSafetyHazard,
                    onRemarksChange = viewModel::updateSafetyRemarks
                )
                "F" -> InspectionSectionFCard(
                    state = state,
                    onActionChange = viewModel::setMaintenanceAction,
                    onOtherActionChange = viewModel::updateOtherMaintenanceAction,
                    onDeadlineChange = viewModel::updateMaintenanceDeadline,
                    onRemarksChange = viewModel::updateMaintenanceRemarks
                )
                "G" -> InspectionSectionGCard(
                    state = state,
                    onPriorityChange = viewModel::updateRecommendedPriority,
                    onJustificationChange = viewModel::updatePriorityJustification
                )
                "H" -> InspectionSectionHCard(
                    state = state,
                    onSubmitClick = viewModel::onOpenSubmitConfirm,
                    onDismissConfirm = viewModel::onDismissSubmitConfirm,
                    onConfirmSubmit = viewModel::onConfirmSubmit,
                    onDoneSuccess = onBack
                )
            }
        }
    }
}
