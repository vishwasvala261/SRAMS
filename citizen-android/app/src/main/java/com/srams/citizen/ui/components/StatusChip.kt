package com.srams.citizen.ui.components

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
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import com.srams.citizen.data.mock.ComplaintStatus
import com.srams.citizen.ui.theme.AccentAmberContainer
import com.srams.citizen.ui.theme.CivicTealDark
import com.srams.citizen.ui.theme.CivicTealLight
import com.srams.citizen.ui.theme.StatusError
import com.srams.citizen.ui.theme.StatusErrorContainer
import com.srams.citizen.ui.theme.StatusInfo
import com.srams.citizen.ui.theme.StatusInfoContainer
import com.srams.citizen.ui.theme.StatusSuccess
import com.srams.citizen.ui.theme.StatusSuccessContainer
import com.srams.citizen.ui.theme.SurfaceVariant
import com.srams.citizen.ui.theme.TextPrimary
import com.srams.citizen.ui.theme.TextSecondary

@Composable
fun StatusChip(
    status: ComplaintStatus,
    modifier: Modifier = Modifier
) {
    val style = statusVisual(status)
    Surface(
        modifier = modifier,
        shape = MaterialTheme.shapes.small,
        color = style.containerColor
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Icon(
                imageVector = style.icon,
                contentDescription = null,
                tint = style.contentColor,
                modifier = Modifier.size(16.dp)
            )
            Text(
                text = status.label,
                style = MaterialTheme.typography.labelMedium,
                color = style.contentColor
            )
        }
    }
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
