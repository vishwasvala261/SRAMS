package com.srams.citizen.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable

private val SramsLightColorScheme = lightColorScheme(
    primary = CivicTeal,
    onPrimary = SurfaceWhite,
    primaryContainer = CivicTealLight,
    onPrimaryContainer = CivicTealDark,
    secondary = AccentAmber,
    onSecondary = TextPrimary,
    secondaryContainer = AccentAmberContainer,
    onSecondaryContainer = TextPrimary,
    background = BackgroundCream,
    onBackground = TextPrimary,
    surface = SurfaceWhite,
    onSurface = TextPrimary,
    surfaceVariant = SurfaceVariant,
    onSurfaceVariant = TextSecondary,
    outline = OutlineSubtle,
    error = StatusError,
    onError = SurfaceWhite,
    errorContainer = StatusErrorContainer,
    onErrorContainer = StatusError
)

@Composable
fun SramsTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = SramsLightColorScheme,
        typography = SramsTypography,
        shapes = SramsShapes,
        content = content
    )
}
