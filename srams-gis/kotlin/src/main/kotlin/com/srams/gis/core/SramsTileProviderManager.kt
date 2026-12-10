package com.srams.gis.core

import com.srams.gis.contracts.TileProviderConfig
import com.srams.gis.contracts.TileProviderMode
import com.srams.gis.contracts.TileRuntimeState
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

/**
 * Kotlin Tile Provider Adapter & Bounded Fallback State Machine.
 *
 * Parity with `srams-gis/core/tileProvider.ts`:
 * - Switches MapTiler -> OSM Dev Fallback after MAX_PRIMARY_TILE_ERRORS (3).
 * - Halts retrying in UNAVAILABLE after MAX_FALLBACK_TILE_ERRORS (3) to stop retry storms.
 * - Caps manual primary retries at MAX_MANUAL_RETRIES (2).
 */
object SramsTileProviderManager {
    const val DEFAULT_OSM_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    const val DEFAULT_OSM_ATTRIBUTION = "© OpenStreetMap contributors"
    const val MAPTILER_ATTRIBUTION = "© MapTiler © OpenStreetMap contributors"
    const val MAPTILER_256_TEMPLATE =
        "https://api.maptiler.com/maps/streets-v2/256/{z}/{x}/{y}.png?key={apiKey}"

    const val MAX_PRIMARY_TILE_ERRORS = 3
    const val MAX_FALLBACK_TILE_ERRORS = 3
    const val MAX_MANUAL_RETRIES = 2

    fun buildOsmFallbackConfig(customAttribution: String = ""): TileProviderConfig =
        TileProviderConfig(
            providerId = "osm",
            providerLabel = "OpenStreetMap (Dev Fallback)",
            urlTemplate = DEFAULT_OSM_TILE_URL,
            attribution = customAttribution.ifBlank { DEFAULT_OSM_ATTRIBUTION },
            maxZoom = 19,
            minZoom = 4,
            tileSize = 256,
            isFallbackProvider = true,
            configWarning = ""
        )

    fun resolveConfig(
        provider: String = "maptiler",
        mapTilerApiKey: String = "",
        customUrlTemplate: String = "",
        customAttribution: String = "",
        maxZoom: Int = 20
    ): TileProviderConfig {
        val reqProvider = provider.trim().lowercase().ifEmpty { "maptiler" }
        val apiKey = mapTilerApiKey.trim()
        val template = customUrlTemplate.trim()
        val safeMaxZoom = maxZoom.coerceIn(10, 22)

        if (template.isNotEmpty()) {
            val needsKey = template.contains("{apiKey}")
            if (!needsKey || apiKey.isNotEmpty()) {
                val resolved = if (needsKey) {
                    template.replace("{apiKey}", URLEncoder.encode(apiKey, StandardCharsets.UTF_8))
                } else {
                    template
                }
                if (resolved.contains("{z}") && resolved.contains("{x}") && resolved.contains("{y}")) {
                    return TileProviderConfig(
                        providerId = reqProvider,
                        providerLabel = if (reqProvider == "maptiler") "MapTiler Cloud" else "Configured Tile Provider",
                        urlTemplate = resolved,
                        attribution = customAttribution.ifBlank {
                            if (reqProvider == "maptiler") MAPTILER_ATTRIBUTION else DEFAULT_OSM_ATTRIBUTION
                        },
                        maxZoom = safeMaxZoom,
                        minZoom = 4,
                        tileSize = 256,
                        isFallbackProvider = false,
                        configWarning = ""
                    )
                }
            }
            return buildOsmFallbackConfig(customAttribution).copy(
                configWarning = "Configured custom tile URL template is incomplete or missing an API key; using OSM fallback."
            )
        }

        if (reqProvider == "maptiler") {
            if (apiKey.isNotEmpty()) {
                return TileProviderConfig(
                    providerId = "maptiler",
                    providerLabel = "MapTiler Cloud",
                    urlTemplate = MAPTILER_256_TEMPLATE.replace(
                        "{apiKey}",
                        URLEncoder.encode(apiKey, StandardCharsets.UTF_8)
                    ),
                    attribution = customAttribution.ifBlank { MAPTILER_ATTRIBUTION },
                    maxZoom = safeMaxZoom,
                    minZoom = 4,
                    tileSize = 256,
                    isFallbackProvider = false,
                    configWarning = ""
                )
            }
            return buildOsmFallbackConfig(customAttribution).copy(
                configWarning = "MapTiler API key not provided. Using OpenStreetMap development tiles under OSM usage policy."
            )
        }

        if (reqProvider == "osm") {
            return buildOsmFallbackConfig(customAttribution).copy(
                maxZoom = maxZoom.coerceIn(10, 19),
                configWarning = "Development OSM tile provider selected. Observe OpenStreetMap tile usage policy."
            )
        }

        return buildOsmFallbackConfig(customAttribution).copy(
            configWarning = "Unsupported provider '$reqProvider'; using OpenStreetMap development fallback."
        )
    }

    fun createRuntimeState(primaryConfig: TileProviderConfig): TileRuntimeState {
        val fallback = buildOsmFallbackConfig()
        val startsFallback = primaryConfig.isFallbackProvider
        return TileRuntimeState(
            primaryConfig = primaryConfig,
            fallbackConfig = fallback,
            activeConfig = primaryConfig,
            mode = if (startsFallback) TileProviderMode.CONFIG_FALLBACK else TileProviderMode.PRIMARY,
            fallbackReason = primaryConfig.configWarning
        )
    }

    fun onTileLoad(state: TileRuntimeState): TileRuntimeState {
        val nextCount = state.tileLoadCount + 1
        return when {
            state.mode == TileProviderMode.PRIMARY && state.primaryErrorCount > 0 ->
                state.copy(tileLoadCount = nextCount, primaryErrorCount = 0, statusMessage = "")
            (state.mode == TileProviderMode.RUNTIME_FALLBACK || state.mode == TileProviderMode.CONFIG_FALLBACK) &&
                state.fallbackErrorCount > 0 ->
                state.copy(tileLoadCount = nextCount, fallbackErrorCount = 0, statusMessage = "")
            else -> state.copy(tileLoadCount = nextCount)
        }
    }

    fun onTileError(state: TileRuntimeState): TileRuntimeState {
        if (state.mode == TileProviderMode.PRIMARY) {
            val nextErr = state.primaryErrorCount + 1
            if (nextErr >= MAX_PRIMARY_TILE_ERRORS) {
                val reason =
                    "Primary basemap (${state.primaryConfig.providerLabel}) failed after $nextErr consecutive tile errors; switched cleanly to OpenStreetMap fallback tiles."
                return state.copy(
                    mode = TileProviderMode.RUNTIME_FALLBACK,
                    activeConfig = state.fallbackConfig.copy(configWarning = reason),
                    primaryErrorCount = nextErr,
                    fallbackErrorCount = 0,
                    fallbackReason = reason,
                    statusMessage = reason
                )
            }
            return state.copy(primaryErrorCount = nextErr)
        }

        if (state.mode == TileProviderMode.RUNTIME_FALLBACK || state.mode == TileProviderMode.CONFIG_FALLBACK) {
            val nextErr = state.fallbackErrorCount + 1
            if (nextErr >= MAX_FALLBACK_TILE_ERRORS) {
                return state.copy(
                    mode = TileProviderMode.UNAVAILABLE,
                    fallbackErrorCount = nextErr,
                    statusMessage = "External basemap tiles are unreachable from primary and OSM fallback providers. Retrying halted."
                )
            }
            return state.copy(fallbackErrorCount = nextErr)
        }

        // Terminal UNAVAILABLE state ignores further tile errors (no loop)
        return state
    }

    fun manualRetryPrimary(state: TileRuntimeState): TileRuntimeState {
        if (state.primaryConfig.isFallbackProvider || state.manualRetriesUsed >= MAX_MANUAL_RETRIES) {
            return state
        }
        return state.copy(
            mode = TileProviderMode.PRIMARY,
            activeConfig = state.primaryConfig,
            primaryErrorCount = 0,
            fallbackErrorCount = 0,
            manualRetriesUsed = state.manualRetriesUsed + 1,
            fallbackReason = "",
            statusMessage = ""
        )
    }
}
