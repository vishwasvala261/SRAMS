package com.srams.gis.contracts

/**
 * Shared SRAMS GIS Kotlin Data Contracts (v1.0.0).
 *
 * Mirrors `srams-gis/contracts/schema/srams-gis-contracts.schema.json` and `contracts/index.ts`.
 * Every field maps 1:1 to the Flask + MySQL backend REST and MVT endpoints.
 */
object SramsGisContractVersion {
    const val VERSION = "1.0.0"
}

enum class RoadCondition(val wireValue: String) {
    GREEN("green"),
    YELLOW("yellow"),
    RED("red"),
    GREY("grey");

    companion object {
        fun fromWire(value: String?): RoadCondition =
            entries.firstOrNull { it.wireValue.equals(value, ignoreCase = true) } ?: GREY
    }
}

enum class MaintenancePriority(val wireValue: String) {
    CRITICAL("critical"),
    HIGH("high"),
    MEDIUM("medium"),
    LOW("low"),
    UNASSESSED("unassessed");

    companion object {
        fun fromWire(value: String?): MaintenancePriority =
            entries.firstOrNull { it.wireValue.equals(value, ignoreCase = true) } ?: UNASSESSED
    }
}

enum class AdminRegionType(val wireValue: String) {
    COUNTRY("country"),
    STATE("state"),
    UNION_TERRITORY("union_territory"),
    DISTRICT("district"),
    SUBDISTRICT("subdistrict"),
    MUNICIPALITY("municipality");

    companion object {
        fun fromWire(value: String?): AdminRegionType =
            entries.firstOrNull { it.wireValue.equals(value, ignoreCase = true) } ?: DISTRICT
    }
}

enum class RegionIntelligenceTier(val wireValue: String) {
    ACTIVE("active"),
    PARTIAL("partial"),
    AWAITING_ACTIVATION("awaiting_activation"),
    CONTEXT_ONLY("context_only");

    companion object {
        fun fromWire(value: String?): RegionIntelligenceTier =
            entries.firstOrNull { it.wireValue.equals(value, ignoreCase = true) } ?: CONTEXT_ONLY
    }
}

enum class CoverageDisplayState(val wireValue: String) {
    MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE("MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE"),
    ROAD_IMPORTED_UNVERIFIED("ROAD_IMPORTED_UNVERIFIED"),
    ROAD_ASSESSED_GREEN("ROAD_ASSESSED_GREEN"),
    ROAD_ASSESSED_YELLOW("ROAD_ASSESSED_YELLOW"),
    ROAD_ASSESSED_RED("ROAD_ASSESSED_RED")
}

enum class TileProviderMode(val wireValue: String) {
    PRIMARY("primary"),
    CONFIG_FALLBACK("config_fallback"),
    RUNTIME_FALLBACK("runtime_fallback"),
    UNAVAILABLE("unavailable")
}

enum class SearchMode(val wireValue: String) {
    CIVILIAN_LOCATION_AWARE("civilian_location_aware"),
    ADMINISTRATOR_JURISDICTION("administrator_jurisdiction");

    companion object {
        fun fromWire(value: String?): SearchMode =
            entries.firstOrNull { it.wireValue.equals(value, ignoreCase = true) }
                ?: CIVILIAN_LOCATION_AWARE
    }
}

enum class WorkStatus(val wireValue: String) {
    REPORTED("reported"),
    SCHEDULED("scheduled"),
    IN_PROGRESS("in_progress"),
    COMPLETED("completed");

    companion object {
        fun fromWire(value: String?): WorkStatus =
            entries.firstOrNull { it.wireValue.equals(value, ignoreCase = true) } ?: REPORTED
    }
}

enum class CitizenIssueType(val wireValue: String, val displayLabel: String) {
    POTHOLE("pothole", "Pothole / Depression"),
    SURFACE_CRACK("surface_crack", "Surface Crack"),
    WATERLOGGING("waterlogging", "Waterlogging / Drainage"),
    RUTTING("rutting", "Wheel Rutting"),
    SHOULDER_DAMAGE("shoulder_damage", "Shoulder Erosion"),
    OTHER("other", "Other Hazard");

    companion object {
        fun fromWire(value: String?): CitizenIssueType =
            entries.firstOrNull { it.wireValue.equals(value, ignoreCase = true) } ?: OTHER
    }
}

enum class AuthRoleType(val wireValue: String) {
    ADMINISTRATION("administration"),
    CIVIL_ENGINEER("civil_engineer");

    companion object {
        fun fromWire(value: String?): AuthRoleType =
            entries.firstOrNull { it.wireValue.equals(value, ignoreCase = true) } ?: ADMINISTRATION
    }
}

enum class AuthRoleImplementationStatus(val wireValue: String) {
    IMPLEMENTED("implemented"),
    PLACEHOLDER_UNIMPLEMENTED("placeholder_unimplemented"),
    PUBLIC_MAP_AND_ANONYMOUS_REPORTING("public_map_and_anonymous_reporting")
}

enum class SramsPlatformRole(
    val capabilityStatus: AuthRoleImplementationStatus,
    val note: String
) {
    ADMINISTRATION(
        AuthRoleImplementationStatus.IMPLEMENTED,
        "Backed by /api/departments/login, /me, /logout (with JTI revocation), engineer provisioning, and maintenance scheduling."
    ),
    CIVIL_ENGINEER(
        AuthRoleImplementationStatus.IMPLEMENTED,
        "Backed by /api/engineers/login, /me, /logout and /api/v1/road-segments/{id}/inspections within department jurisdiction."
    ),
    CITIZEN(
        AuthRoleImplementationStatus.PUBLIC_MAP_AND_ANONYMOUS_REPORTING,
        "Public map navigation, search & anonymous road reporting (/api/v1/reports) without citizen user accounts."
    )
}

data class BoundingBox(
    val minLon: Double,
    val minLat: Double,
    val maxLon: Double,
    val maxLat: Double
) {
    fun toQueryParam(): String = "$minLon,$minLat,$maxLon,$maxLat"
}

data class GeoPoint(
    val lon: Double,
    val lat: Double
)

data class ApiErrorDetail(
    val code: String,
    val message: String,
    val fields: Map<String, String> = emptyMap()
)

data class AdminRegionSummary(
    val regionId: String,
    val name: String,
    val regionType: AdminRegionType,
    val adminLevel: Int?,
    val parentRegionId: String?,
    val countryCode: String,
    val osmRelationId: Long?,
    val lgdCode: String?,
    val lgdMatchStatus: String,
    val verificationStatus: String,
    val activationStatus: String,
    val activatedAt: String?,
    val bbox: BoundingBox,
    val intelligenceTier: RegionIntelligenceTier = RegionIntelligenceTier.CONTEXT_ONLY,
    val intelligenceLabel: String = "",
    val hasActiveRoads: Boolean = false,
    val activeSegmentCount: Int = 0,
    val activeRoadLengthKm: Double = 0.0,
    val rawGeoJsonGeometry: String? = null
)

data class ActiveCoverageRegion(
    val regionId: String,
    val regionSlug: String,
    val regionName: String,
    val regionType: AdminRegionType,
    val country: String,
    val state: String?,
    val coverageStatus: String,
    val roadGeometryAvailable: Boolean,
    val assessmentAvailable: Boolean,
    val segmentCount: Int,
    val assessedSegments: Int,
    val totalRoadLengthKm: Double,
    val bbox: BoundingBox
)

data class GisCoverageResponse(
    val activeRegions: List<ActiveCoverageRegion>,
    val viewportInCoverage: Boolean,
    val totalActiveRegions: Int
)

data class NationalHierarchyStats(
    val countries: Int,
    val states: Int,
    val unionTerritories: Int,
    val statesAndUnionTerritories: Int,
    val districts: Int,
    val subdistricts: Int,
    val municipalities: Int,
    val totalRegions: Int,
    val verifiedBoundaryRegions: Int,
    val lgdVerifiedRegions: Int
)

data class NationalCoverageStats(
    val activatedRegionsCount: Int,
    val awaitingActivationRegionsCount: Int,
    val activatedMunicipalitiesCount: Int,
    val awaitingActivationMunicipalitiesCount: Int,
    val statesWithActiveIntelligence: Int,
    val districtsWithActiveIntelligence: Int,
    val geographicAvailabilityStatesPct: Double,
    val geographicAvailabilityStatesDenominator: Int,
    val geographicVerifiedBoundariesPct: Double,
    val geographicVerifiedBoundariesDenominator: Int,
    val intelligenceCoverageMunicipalitiesPct: Double,
    val intelligenceCoverageMunicipalitiesDenominator: Int,
    val intelligenceCoverageStatesPct: Double,
    val intelligenceCoverageStatesDenominator: Int
)

data class NationalRoadsStats(
    val totalImportedSegments: Int,
    val totalMonitoredLengthKm: Double,
    val assessedSegments: Int,
    val unverifiedSegments: Int,
    val greenSegments: Int,
    val yellowSegments: Int,
    val redSegments: Int,
    val totalReports: Int
)

data class StateCoverageSummary(
    val regionId: String,
    val name: String,
    val regionType: AdminRegionType,
    val lgdCode: String?,
    val intelligenceTier: RegionIntelligenceTier,
    val hasActiveRoads: Boolean,
    val activeSegmentCount: Int,
    val activeRoadLengthKm: Double,
    val districtCount: Int,
    val bbox: BoundingBox
)

data class NationalOverviewResponse(
    val hierarchy: NationalHierarchyStats,
    val coverage: NationalCoverageStats,
    val roads: NationalRoadsStats,
    val activeRegions: List<AdminRegionSummary>,
    val statesSummary: List<StateCoverageSummary>
)

data class GisSummaryResponse(
    val totalSegments: Int,
    val totalRoadLengthKm: Double,
    val assessedSegments: Int,
    val unverifiedSegments: Int,
    val greenSegments: Int,
    val yellowSegments: Int,
    val redSegments: Int,
    val highPrioritySegments: Int,
    val totalReports: Int
)

enum class SearchStatus(val wireValue: String) {
    MATCHES_FOUND("matches_found"),
    REGION_MAPPED_NO_IMPORTED_ROADS("region_mapped_no_imported_roads"),
    NO_MATCHING_ROADS_IN_DB("no_matching_roads_in_db");

    companion object {
        fun fromWire(value: String?): SearchStatus = when (value?.lowercase()) {
            "region_mapped_no_imported_roads" -> REGION_MAPPED_NO_IMPORTED_ROADS
            "no_matching_roads_in_db" -> NO_MATCHING_ROADS_IN_DB
            else -> MATCHES_FOUND
        }
    }
}

data class RoadAssessmentSummary(
    val assessedSegments: Int = 0,
    val unassessedSegments: Int = 0,
    val totalSegments: Int = 0,
    val status: String = "unassessed"
)

data class SearchLocationContext(
    val query: String,
    val matched: Boolean,
    val regionId: String? = null,
    val regionName: String? = null,
    val regionType: String? = null,
    val activationStatus: String? = null,
    val hasImportedRoads: Boolean = false
)

data class RoadSearchPortion(
    val bbox: BoundingBox,
    val center: GeoPoint,
    val segmentCount: Int,
    val segmentIds: List<String>
)

data class RoadSearchResultItem(
    val resultType: String,
    val segmentId: String,
    val representativeSegmentId: String?,
    val segmentIds: List<String>,
    val segmentCount: Int,
    val roadName: String?,
    val displayTitle: String,
    val altName: String?,
    val nameMr: String?,
    val roadRef: String?,
    val highway: String,
    val condition: RoadCondition,
    val maintenancePriority: MaintenancePriority,
    val segmentLengthM: Double,
    val bbox: BoundingBox,
    val portions: List<RoadSearchPortion>,
    val hasDisconnectedPortions: Boolean,
    val center: GeoPoint,
    val distanceKm: Double?,
    val stateName: String?,
    val districtName: String?,
    val municipalityName: String?,
    val locality: String?,
    val primaryOsmWayId: Long,
    val sramsIntelligenceAvailable: Boolean,
    val matchedVia: List<String>,
    val roadExistsInDb: Boolean = true,
    val jurisdictionActive: Boolean = sramsIntelligenceAvailable,
    val jurisdictionStatus: String = if (sramsIntelligenceAvailable) "active" else "inactive",
    val assessmentAvailable: Boolean = false,
    val assessmentSummary: RoadAssessmentSummary? = null
)

data class RoadSearchResponse(
    val items: List<RoadSearchResultItem>,
    val totalGroups: Int,
    val limit: Int,
    val offset: Int,
    val groupBy: String,
    val searchMode: SearchMode,
    val authorizedJurisdiction: String? = null,
    val authorizedRegionIds: List<String> = emptyList(),
    val jurisdictionUnmappedInGis: Boolean = false,
    val searchStatus: SearchStatus = if (items.isNotEmpty()) SearchStatus.MATCHES_FOUND else SearchStatus.NO_MATCHING_ROADS_IN_DB,
    val searchScope: String = "national",
    val locationContext: SearchLocationContext? = null,
    val gpsRankingApplied: Boolean = false,
    val gpsOverriddenByExplicitLocation: Boolean = false,
    val activeRegionOnlyFilter: Boolean = false
)

data class RoadSegmentProperties(
    val segmentId: String,
    val segmentKey: String,
    val roadName: String?,
    val roadRef: String?,
    val highway: String,
    val networkLayer: String,
    val surface: String?,
    val lanes: Int?,
    val segmentLengthM: Double,
    val condition: RoadCondition,
    val assessmentStatus: String,
    val reportCount: Int,
    val maintenancePriority: MaintenancePriority,
    val primaryOsmWayId: Long,
    val stateName: String? = null,
    val districtName: String? = null,
    val municipalityName: String? = null,
    val nameMr: String? = null,
    val altName: String? = null,
    val jurisdictionActive: Boolean = false,
    val jurisdictionStatus: String = "inactive",
    val sramsIntelligenceAvailable: Boolean = false,
    val assessmentAvailable: Boolean = false
)

data class RoadAssessmentItem(
    val assessmentId: String,
    val condition: RoadCondition,
    val assessmentStatus: String,
    val evidenceCount: Int,
    val uniqueDamageCount: Int,
    val priorityScore: Double?,
    val maintenancePriority: MaintenancePriority,
    val assessedAt: String
)

data class AiDetectionItem(
    val detectionId: String? = null,
    val damageType: String,
    val severity: String,
    val confidence: Double,
    val modelVersion: String
)

data class CitizenReportItem(
    val reportId: String,
    val segmentId: String?,
    val latitude: Double,
    val longitude: Double,
    val locationAccuracyM: Double?,
    val issueType: String? = null,
    val description: String? = null,
    val matchingStatus: String,
    val processingStatus: String,
    val privacyStatus: String,
    val facesDetected: Int = 0,
    val platesDetected: Int = 0,
    val processedImageStorageKey: String?,
    val submittedAt: String,
    val aiDetections: List<AiDetectionItem> = emptyList()
)

data class MaintenanceActionItem(
    val actionId: String,
    val segmentId: String? = null,
    val roadName: String? = null,
    val roadRef: String? = null,
    val highway: String? = null,
    val actorRole: String,
    val actorId: String,
    val previousCondition: RoadCondition?,
    val newCondition: RoadCondition,
    val previousPriority: MaintenancePriority?,
    val newPriority: MaintenancePriority,
    val workStatus: WorkStatus,
    val assignedEngineerCode: String? = null,
    val scheduledDate: String? = null,
    val inspectionNotes: String?,
    val evidenceRedactedKey: String? = null,
    val evidencePrivacyStatus: String? = null,
    val createdAt: String?
)

data class MaintenanceQueueResponse(
    val items: List<MaintenanceActionItem>,
    val total: Int,
    val limit: Int,
    val offset: Int,
    val authorizedJurisdiction: String? = null
)

data class RoadSegmentDetailResponse(
    val segmentProperties: RoadSegmentProperties,
    val rawGeoJsonGeometry: String,
    val assessments: List<RoadAssessmentItem>,
    val sourceWayIds: List<Long>,
    val maintenanceActions: List<MaintenanceActionItem> = emptyList(),
    val jurisdictionActive: Boolean = segmentProperties.jurisdictionActive,
    val jurisdictionStatus: String = segmentProperties.jurisdictionStatus,
    val sramsIntelligenceAvailable: Boolean = segmentProperties.sramsIntelligenceAvailable,
    val assessmentAvailable: Boolean = segmentProperties.assessmentAvailable
)

data class CitizenReportSubmitResult(
    val reportId: String,
    val segmentId: String?,
    val matchingStatus: String,
    val matchDistanceM: Double?,
    val issueType: String? = null,
    val duplicateGroupId: String,
    val duplicateOfReportId: String?,
    val privacyStatus: String,
    val facesDetected: Int = 0,
    val platesDetected: Int = 0,
    val processedImageStorageKey: String?,
    val aiStatus: String? = null,
    val aiDetections: List<AiDetectionItem> = emptyList()
)

data class CivilEngineerPrincipal(
    val engineerId: String,
    val engineerCode: String,
    val fullName: String,
    val email: String,
    val designation: String,
    val departmentId: String,
    val departmentName: String,
    val stateCode: String,
    val stateName: String,
    val districtId: String,
    val districtName: String,
    val governingBodyId: String,
    val governingBodyName: String,
    val scopeLevel: String,
    val authorizedRegionIds: List<String>
)

data class CivilEngineerAuthSession(
    val token: String,
    val expiresIn: Long,
    val principal: CivilEngineerPrincipal
)

data class TileProviderConfig(
    val providerId: String,
    val providerLabel: String,
    val urlTemplate: String,
    val attribution: String,
    val maxZoom: Int,
    val minZoom: Int,
    val tileSize: Int,
    val isFallbackProvider: Boolean,
    val configWarning: String
)

data class TileRuntimeState(
    val primaryConfig: TileProviderConfig,
    val fallbackConfig: TileProviderConfig,
    val activeConfig: TileProviderConfig,
    val mode: TileProviderMode,
    val primaryErrorCount: Int = 0,
    val fallbackErrorCount: Int = 0,
    val manualRetriesUsed: Int = 0,
    val tileLoadCount: Int = 0,
    val fallbackReason: String = "",
    val statusMessage: String = ""
)

data class DepartmentAdminPrincipal(
    val departmentId: String,
    val administrationId: String,
    val role: String,
    val adminNumber: Int,
    val departmentName: String,
    val stateCode: String,
    val stateName: String,
    val districtId: String,
    val districtName: String,
    val governingBodyId: String,
    val governingBodyName: String,
    val governingBodyType: String,
    val scopeLevel: String,
    val authorizedRegionIds: List<String>
)

data class DepartmentAuthSession(
    val token: String,
    val expiresIn: Long,
    val principal: DepartmentAdminPrincipal
)
