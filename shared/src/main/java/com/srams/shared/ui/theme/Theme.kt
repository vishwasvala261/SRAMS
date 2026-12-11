package com.srams.shared.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable

private val SramsLightColorScheme = lightColorScheme(
    primary = CivicTeal,
    onPrimary = OnCivicTeal,
    primaryContainer = CivicTealContainer,
    onPrimaryContainer = CivicTealDark,
    secondary = AccentAmber,
    onSecondary = OnAccentAmber,
    secondaryContainer = AccentAmberContainer,
    onSecondaryContainer = OnAccentAmber,
    background = BackgroundCream,
    onBackground = TextPrimary,
    surface = SurfaceWhite,
    onSurface = TextPrimary,
    surfaceVariant = SurfaceVariantTint,
    onSurfaceVariant = TextSecondary,
    outline = OutlineMuted,
    error = ErrorRed,
    onError = OnCivicTeal,
    errorContainer = ErrorContainer,
    onErrorContainer = ErrorRed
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

private val CitizenLightColorScheme = lightColorScheme(
    primary = CivicTeal,
    onPrimary = SurfaceWhite,
    primaryContainer = CitizenPrimaryContainer,
    onPrimaryContainer = CivicTealDark,
    secondary = AccentAmber,
    onSecondary = TextPrimary,
    secondaryContainer = CitizenSecondaryContainer,
    onSecondaryContainer = TextPrimary,
    background = BackgroundCream,
    onBackground = TextPrimary,
    surface = SurfaceWhite,
    onSurface = TextPrimary,
    surfaceVariant = SurfaceVariant,
    onSurfaceVariant = CitizenOnSurfaceVariant,
    outline = CitizenOutline,
    error = StatusError,
    onError = SurfaceWhite,
    errorContainer = StatusErrorContainer,
    onErrorContainer = StatusError
)

@Composable
fun CitizenTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = CitizenLightColorScheme,
        typography = SramsCitizenTypography,
        shapes = SramsCitizenShapes,
        content = content
    )
}
