package com.srams.app.engineer.ui.components

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import com.srams.shared.ui.components.EmptyState
import com.srams.shared.ui.components.ErrorState
import com.srams.shared.ui.components.LoadingState

@Composable
fun LoadingStateView(loadingText: String? = null, modifier: Modifier = Modifier) {
    LoadingState(loadingText = loadingText, modifier = modifier)
}

@Composable
fun EmptyStateView(
    title: String,
    message: String,
    actionLabel: String? = null,
    onAction: (() -> Unit)? = null,
    modifier: Modifier = Modifier
) {
    EmptyState(
        title = title,
        message = message,
        actionLabel = actionLabel,
        onAction = onAction,
        modifier = modifier
    )
}

// Website source: src/pages/engineer/MyInspections.jsx line 283 ("Retry")
@Composable
fun ErrorStateView(
    message: String,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    ErrorState(
        message = message,
        retryLabel = "Retry",
        onRetry = onRetry,
        modifier = modifier
    )
}
