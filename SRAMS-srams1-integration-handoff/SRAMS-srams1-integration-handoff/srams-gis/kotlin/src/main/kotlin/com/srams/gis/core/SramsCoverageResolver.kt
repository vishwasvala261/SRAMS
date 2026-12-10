package com.srams.gis.core

import com.srams.gis.contracts.AdminRegionSummary
import com.srams.gis.contracts.ActiveCoverageRegion
import com.srams.gis.contracts.CoverageDisplayState
import com.srams.gis.contracts.RegionIntelligenceTier
import com.srams.gis.contracts.RoadCondition

object SramsGisPalette {
    const val INDIA_CENTER_LAT = 22.3511
    const val INDIA_CENTER_LON = 78.6677
    const val INDIA_INITIAL_ZOOM = 5.0

    val CONDITION_COLORS: Map<RoadCondition, String> = mapOf(
        RoadCondition.GREEN to "#16A34A",
        RoadCondition.YELLOW to "#EAB308",
        RoadCondition.RED to "#DC2626",
        RoadCondition.GREY to "#6B7280"
    )

    val REGION_ACTIVATION_COLORS: Map<RegionIntelligenceTier, String> = mapOf(
        RegionIntelligenceTier.ACTIVE to "#15803D",
        RegionIntelligenceTier.PARTIAL to "#0F766E",
        RegionIntelligenceTier.AWAITING_ACTIVATION to "#D97706",
        RegionIntelligenceTier.CONTEXT_ONLY to "#64748B"
    )

    fun resolveCoverageDisplayState(
        viewportInCoverage: Boolean,
        selectedCondition: RoadCondition?
    ): CoverageDisplayState {
        if (selectedCondition != null) {
            return when (selectedCondition) {
                RoadCondition.GREEN -> CoverageDisplayState.ROAD_ASSESSED_GREEN
                RoadCondition.YELLOW -> CoverageDisplayState.ROAD_ASSESSED_YELLOW
                RoadCondition.RED -> CoverageDisplayState.ROAD_ASSESSED_RED
                RoadCondition.GREY -> CoverageDisplayState.ROAD_IMPORTED_UNVERIFIED
            }
        }
        return if (viewportInCoverage) {
            CoverageDisplayState.ROAD_IMPORTED_UNVERIFIED
        } else {
            CoverageDisplayState.MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE
        }
    }

    fun formatCoverageNotice(activeRegions: List<ActiveCoverageRegion>): String {
        val names = activeRegions.mapNotNull { it.regionName.takeIf(String::isNotBlank) }
        return if (names.isNotEmpty()) {
            "Map available. SRAMS road intelligence is currently activated for ${names.joinToString(", ")}."
        } else {
            "Map available. SRAMS road intelligence is not yet activated in this viewport."
        }
    }

    fun formatInactiveSelectionNotice(region: AdminRegionSummary): String {
        val typeLabel = region.regionType.wireValue.replace('_', ' ')
        return "${region.name} ($typeLabel) has a mapped administrative boundary, but SRAMS road intelligence is not yet activated here. No local road segments or assessments are implied by external map tiles."
    }
}
