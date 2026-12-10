package com.srams.gis.android

import com.srams.gis.contracts.BoundingBox
import com.srams.gis.contracts.RegionIntelligenceTier
import com.srams.gis.contracts.RoadCondition
import com.srams.gis.contracts.TileProviderConfig
import com.srams.gis.core.GpsLocationReading
import com.srams.gis.core.SramsGisPalette
import com.srams.gis.core.SramsLocationBridge
import com.srams.gis.core.SramsTileProviderManager
import com.srams.gis.sdk.SramsGisClient
import org.json.JSONArray
import org.json.JSONObject

/**
 * Target-agnostic Android map adapter contract so mobile apps can plug in MapLibre Native Android
 * without rewriting coverage separation, MVT styling, or tile fallback logic.
 */
interface SramsAndroidMapAdapter {
    fun buildStyleJson(
        tileConfig: TileProviderConfig,
        vectorTileUrlTemplate: String,
        showBoundaries: Boolean = true
    ): String

    fun onFeatureTapped(properties: Map<String, Any?>)
}

interface SramsMapInteractionListener {
    fun onRoadSegmentClicked(segmentId: String)
    fun onCorridorZoomRequested(osmWayId: Long)
    fun onAdminRegionClicked(regionId: String)
    fun onTileProviderError()
    fun onTileProviderLoaded()
}

/**
 * MapLibre GL Style Specification builder + lifecycle bridge for native Android apps.
 * Keeps MapTiler / OSM basemap strictly separate from SRAMS MySQL MVT intelligence layers.
 */
class MapLibreSramsAdapter(
    private val gisClient: SramsGisClient,
    private val interactionListener: SramsMapInteractionListener
) : SramsAndroidMapAdapter {

    private var tileState = SramsTileProviderManager.createRuntimeState(
        SramsTileProviderManager.resolveConfig()
    )

    fun configureTileProvider(
        provider: String,
        mapTilerApiKey: String,
        customUrlTemplate: String = ""
    ) {
        tileState = SramsTileProviderManager.createRuntimeState(
            SramsTileProviderManager.resolveConfig(
                provider = provider,
                mapTilerApiKey = mapTilerApiKey,
                customUrlTemplate = customUrlTemplate
            )
        )
    }

    fun activeTileConfig(): TileProviderConfig = tileState.activeConfig

    fun handleTileError(): TileProviderConfig {
        tileState = SramsTileProviderManager.onTileError(tileState)
        interactionListener.onTileProviderError()
        return tileState.activeConfig
    }

    fun handleTileLoaded() {
        tileState = SramsTileProviderManager.onTileLoad(tileState)
        interactionListener.onTileProviderLoaded()
    }

    override fun buildStyleJson(
        tileConfig: TileProviderConfig,
        vectorTileUrlTemplate: String,
        showBoundaries: Boolean
    ): String {
        val sources = JSONObject()
            .put(
                "srams-basemap",
                JSONObject()
                    .put("type", "raster")
                    .put("tiles", JSONArray().put(tileConfig.urlTemplate))
                    .put("tileSize", tileConfig.tileSize)
                    .put("minzoom", tileConfig.minZoom)
                    .put("maxzoom", tileConfig.maxZoom)
                    .put("attribution", tileConfig.attribution)
            )
            .put(
                "srams-mvt",
                JSONObject()
                    .put("type", "vector")
                    .put("tiles", JSONArray().put(vectorTileUrlTemplate))
                    .put("minzoom", 4)
                    .put("maxzoom", 16)
            )

        val layers = JSONArray()
            .put(
                JSONObject()
                    .put("id", "external-basemap-layer")
                    .put("type", "raster")
                    .put("source", "srams-basemap")
            )

        if (showBoundaries) {
            layers.put(
                JSONObject()
                    .put("id", "srams-admin-regions-fill")
                    .put("type", "fill")
                    .put("source", "srams-mvt")
                    .put("source-layer", "admin_regions")
                    .put(
                        "paint",
                        JSONObject()
                            .put(
                                "fill-color",
                                JSONArray()
                                    .put("match")
                                    .put(JSONArray().put("get").put("intelligence_tier"))
                                    .put(RegionIntelligenceTier.ACTIVE.wireValue)
                                    .put(SramsGisPalette.REGION_ACTIVATION_COLORS[RegionIntelligenceTier.ACTIVE])
                                    .put(RegionIntelligenceTier.PARTIAL.wireValue)
                                    .put(SramsGisPalette.REGION_ACTIVATION_COLORS[RegionIntelligenceTier.PARTIAL])
                                    .put(RegionIntelligenceTier.AWAITING_ACTIVATION.wireValue)
                                    .put(SramsGisPalette.REGION_ACTIVATION_COLORS[RegionIntelligenceTier.AWAITING_ACTIVATION])
                                    .put(SramsGisPalette.REGION_ACTIVATION_COLORS[RegionIntelligenceTier.CONTEXT_ONLY])
                            )
                            .put("fill-opacity", 0.12)
                    )
            )
        }

        layers.put(
            JSONObject()
                .put("id", "srams-road-segments-line")
                .put("type", "line")
                .put("source", "srams-mvt")
                .put("source-layer", "road_segments")
                .put(
                    "paint",
                    JSONObject()
                        .put(
                            "line-color",
                            JSONArray()
                                .put("match")
                                .put(JSONArray().put("get").put("condition"))
                                .put(RoadCondition.GREEN.wireValue)
                                .put(SramsGisPalette.CONDITION_COLORS[RoadCondition.GREEN])
                                .put(RoadCondition.YELLOW.wireValue)
                                .put(SramsGisPalette.CONDITION_COLORS[RoadCondition.YELLOW])
                                .put(RoadCondition.RED.wireValue)
                                .put(SramsGisPalette.CONDITION_COLORS[RoadCondition.RED])
                                .put(SramsGisPalette.CONDITION_COLORS[RoadCondition.GREY])
                        )
                        .put("line-width", 3.2)
                        .put("line-opacity", 0.9)
                )
        )

        return JSONObject()
            .put("version", 8)
            .put("name", "SRAMS National GIS Style")
            .put("center", JSONArray().put(SramsGisPalette.INDIA_CENTER_LON).put(SramsGisPalette.INDIA_CENTER_LAT))
            .put("zoom", SramsGisPalette.INDIA_INITIAL_ZOOM)
            .put("sources", sources)
            .put("layers", layers)
            .toString()
    }

    override fun onFeatureTapped(properties: Map<String, Any?>) {
        val segmentId = properties["segment_id"] as? String
        if (!segmentId.isNullOrBlank()) {
            interactionListener.onRoadSegmentClicked(segmentId)
            return
        }
        val wayIdNum = (properties["osm_way_id"] as? Number)?.toLong()
        if (wayIdNum != null && wayIdNum > 0L) {
            interactionListener.onCorridorZoomRequested(wayIdNum)
            return
        }
        val regionId = properties["region_id"] as? String
        if (!regionId.isNullOrBlank()) {
            interactionListener.onAdminRegionClicked(regionId)
        }
    }

    fun checkViewportCoverage(bbox: BoundingBox) = gisClient.fetchCoverage(bbox)

    fun buildCorridorHighlightGeoJson(corridorSegmentIds: List<String>, limit: Int = 500): String =
        gisClient.fetchRoadSegmentsByIdsGeoJson(corridorSegmentIds, limit)

    fun isLocationReadingUsable(reading: GpsLocationReading): Boolean =
        SramsLocationBridge.isUsableForRoadMatch(reading)

    fun onDestroy() {
        // Host Activity/Fragment detaches MapView listeners cleanly; resets transient error counters
        tileState = SramsTileProviderManager.createRuntimeState(tileState.primaryConfig)
    }
}
