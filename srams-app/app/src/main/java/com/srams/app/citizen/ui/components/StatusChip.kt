package com.srams.app.citizen.ui.components

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.DoneAll
import androidx.compose.material.icons.rounded.Engineering
import androidx.compose.material.icons.rounded.Event
import androidx.compose.material.icons.rounded.HelpOutline
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.PriorityHigh
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import com.srams.app.citizen.data.mock.ComplaintStatus
import com.srams.shared.ui.components.StatusPill
import com.srams.shared.ui.theme.AccentAmberContainer
import com.srams.shared.ui.theme.CivicTealDark
import com.srams.shared.ui.theme.CivicTealLight
import com.srams.shared.ui.theme.StatusError
import com.srams.shared.ui.theme.StatusErrorContainer
import com.srams.shared.ui.theme.StatusInfo
import com.srams.shared.ui.theme.StatusInfoContainer
import com.srams.shared.ui.theme.StatusSuccess
import com.srams.shared.ui.theme.StatusSuccessContainer
import com.srams.shared.ui.theme.SurfaceVariant
import com.srams.shared.ui.theme.TextPrimary
import com.srams.shared.ui.theme.TextSecondary

@Composable
fun StatusChip(
    status: ComplaintStatus,
    modifier: Modifier = Modifier
) {
    val style = statusVisual(status)
    StatusPill(
        label = status.label,
        containerColor = style.containerColor,
        contentColor = style.contentColor,
        icon = style.icon,
        modifier = modifier
    )
}

private data class StatusVisual(
    val icon: ImageVector,
    val containerColor: Color,
    val contentColor: Color
)

private fun statusVisual(status: ComplaintStatus): StatusVisual = when (status) {
    ComplaintStatus.SUBMITTED -> StatusVisual(Icons.Rounded.Schedule, StatusInfoContainer, StatusInfo)
    ComplaintStatus.UNDER_ASSESSMENT -> StatusVisual(Icons.Rounded.Visibility, StatusInfoContainer, StatusInfo)
    ComplaintStatus.PRIORITY_QUEUE -> StatusVisual(Icons.Rounded.PriorityHigh, AccentAmberContainer, TextPrimary)
    ComplaintStatus.ENGINEER_ASSIGNED -> StatusVisual(Icons.Rounded.Engineering, CivicTealLight, CivicTealDark)
    ComplaintStatus.INSPECTION_SCHEDULED -> StatusVisual(Icons.Rounded.Event, CivicTealLight, CivicTealDark)
    ComplaintStatus.REPAIR_IN_PROGRESS -> StatusVisual(Icons.Rounded.Build, AccentAmberContainer, TextPrimary)
    ComplaintStatus.RESOLVED -> StatusVisual(Icons.Rounded.CheckCircle, StatusSuccessContainer, StatusSuccess)
    ComplaintStatus.NEEDS_MORE_INFO -> StatusVisual(Icons.Rounded.Info, StatusErrorContainer, StatusError)
    ComplaintStatus.CLOSED -> StatusVisual(Icons.Rounded.DoneAll, SurfaceVariant, TextSecondary)
    ComplaintStatus.UNKNOWN -> StatusVisual(Icons.Rounded.HelpOutline, SurfaceVariant, TextSecondary)
}
