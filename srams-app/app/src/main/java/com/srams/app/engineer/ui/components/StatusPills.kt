package com.srams.app.engineer.ui.components

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.EditNote
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import com.srams.shared.ui.components.StatusPill as SharedStatusPill
import com.srams.shared.ui.theme.AccentAmber
import com.srams.shared.ui.theme.AccentAmberContainer
import com.srams.shared.ui.theme.CivicTeal
import com.srams.shared.ui.theme.CivicTealContainer
import com.srams.shared.ui.theme.ErrorContainer
import com.srams.shared.ui.theme.ErrorRed
import com.srams.shared.ui.theme.OnAccentAmber
import com.srams.shared.ui.theme.SuccessContainer
import com.srams.shared.ui.theme.SuccessGreen
import com.srams.shared.ui.theme.SurfaceVariantTint
import com.srams.shared.ui.theme.TextPrimary
import com.srams.shared.ui.theme.WarningContainer
import com.srams.shared.ui.theme.WarningOrange

@Composable
fun StatusPill(label: String, modifier: Modifier = Modifier) {
    val (bg, fg, icon) = when (label) {
        "Completed", "SUBMITTED", "Submitted", "On Time" ->
            Triple(SuccessContainer, SuccessGreen, Icons.Outlined.CheckCircle)
        "Missed", "Immediate", "Immediate / Emergency" ->
            Triple(ErrorContainer, ErrorRed, Icons.Outlined.WarningAmber)
        "In Progress", "Pending", "Upcoming" ->
            Triple(AccentAmberContainer, OnAccentAmber, Icons.Outlined.Schedule)
        "DRAFT", "Draft" ->
            Triple(CivicTealContainer, CivicTeal, Icons.Outlined.EditNote)
        "High", "High / Urgent" ->
            Triple(WarningContainer, WarningOrange, Icons.Outlined.WarningAmber)
        "Moderate", "Moderate / No Urgency" ->
            Triple(AccentAmberContainer, AccentAmber.copy(alpha = 0.9f), Icons.Outlined.Schedule)
        "Low", "Low / Routine" ->
            Triple(SuccessContainer, SuccessGreen, Icons.Outlined.CheckCircle)
        else ->
            Triple(SurfaceVariantTint, TextPrimary, Icons.Outlined.Schedule)
    }

    SharedStatusPill(
        label = label,
        containerColor = bg,
        contentColor = fg,
        icon = icon,
        modifier = modifier
    )
}
