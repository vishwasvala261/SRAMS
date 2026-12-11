package com.srams.gis.sdk

import com.srams.gis.contracts.ActiveCoverageRegion
import com.srams.gis.contracts.AdminRegionSummary
import com.srams.gis.contracts.AdminRegionType
import com.srams.gis.contracts.AiDetectionItem
import com.srams.gis.contracts.ApiErrorDetail
import com.srams.gis.contracts.AuthRoleType
import com.srams.gis.contracts.BoundingBox
import com.srams.gis.contracts.CitizenIssueType
import com.srams.gis.contracts.CitizenReportItem
import com.srams.gis.contracts.CitizenReportSubmitResult
import com.srams.gis.contracts.CivilEngineerAuthSession
import com.srams.gis.contracts.CivilEngineerPrincipal
import com.srams.gis.contracts.DepartmentAdminPrincipal
import com.srams.gis.contracts.DepartmentAuthSession
import com.srams.gis.contracts.GeoPoint
import com.srams.gis.contracts.GisCoverageResponse
import com.srams.gis.contracts.GisSummaryResponse
import com.srams.gis.contracts.MaintenanceActionItem
import com.srams.gis.contracts.MaintenancePriority
import com.srams.gis.contracts.MaintenanceQueueResponse
import com.srams.gis.contracts.NationalCoverageStats
import com.srams.gis.contracts.NationalHierarchyStats
import com.srams.gis.contracts.NationalOverviewResponse
import com.srams.gis.contracts.NationalRoadsStats
import com.srams.gis.contracts.RegionIntelligenceTier
import com.srams.gis.contracts.RoadAssessmentItem
import com.srams.gis.contracts.RoadAssessmentSummary
import com.srams.gis.contracts.RoadCondition
import com.srams.gis.contracts.RoadSearchPortion
import com.srams.gis.contracts.RoadSearchResponse
import com.srams.gis.contracts.RoadSearchResultItem
import com.srams.gis.contracts.RoadSegmentDetailResponse
import com.srams.gis.contracts.RoadSegmentProperties
import com.srams.gis.contracts.SearchLocationContext
import com.srams.gis.contracts.SearchMode
import com.srams.gis.contracts.SearchStatus
import com.srams.gis.contracts.StateCoverageSummary
import com.srams.gis.contracts.WorkStatus
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.ByteArrayOutputStream
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets
import java.util.UUID

data class HttpResponseData(
    val statusCode: Int,
    val body: String
)

interface SramsHttpTransport {
    fun request(
        method: String,
        url: String,
        headers: Map<String, String> = emptyMap(),
        jsonBody: String? = null
    ): HttpResponseData

    fun requestRaw(
        method: String,
        url: String,
        headers: Map<String, String> = emptyMap(),
        contentType: String? = null,
        rawBody: ByteArray? = null
    ): HttpResponseData = request(
        method = method,
        url = url,
        headers = if (contentType != null) headers + ("Content-Type" to contentType) else headers,
        jsonBody = rawBody?.toString(StandardCharsets.UTF_8)
    )
}

class HttpUrlConnectionTransport(
    private val connectTimeoutMs: Int = 10_000,
    private val readTimeoutMs: Int = 25_000
) : SramsHttpTransport {
    override fun request(
        method: String,
        url: String,
        headers: Map<String, String>,
        jsonBody: String?
    ): HttpResponseData = requestRaw(
        method = method,
        url = url,
        headers = headers,
        contentType = if (jsonBody != null) "application/json" else null,
        rawBody = jsonBody?.toByteArray(StandardCharsets.UTF_8)
    )

    override fun requestRaw(
        method: String,
        url: String,
        headers: Map<String, String>,
        contentType: String?,
        rawBody: ByteArray?
    ): HttpResponseData {
        val conn = (URL(url).openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = connectTimeoutMs
            readTimeout = readTimeoutMs
            headers.forEach { (k, v) -> setRequestProperty(k, v) }
            if (rawBody != null) {
                doOutput = true
                if (!contentType.isNullOrBlank()) {
                    setRequestProperty("Content-Type", contentType)
                }
            }
        }
        return try {
            if (rawBody != null) {
                conn.outputStream.use { out -> out.write(rawBody) }
            }
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.let {
                BufferedReader(InputStreamReader(it, StandardCharsets.UTF_8)).use { r -> r.readText() }
            } ?: ""
            HttpResponseData(code, text)
        } finally {
            conn.disconnect()
        }
    }
}

class SramsGisApiException(
    val statusCode: Int,
    val errorDetail: ApiErrorDetail
) : RuntimeException("[${errorDetail.code}] ${errorDetail.message}")

/**
 * Native Kotlin SDK client consuming the existing Flask + MySQL SRAMS GIS single source of truth.
 */
class SramsGisClient(
    apiRootUrl: String,
    private val transport: SramsHttpTransport = HttpUrlConnectionTransport(),
    private var authTokenProvider: () -> String? = { null },
    private var onUnauthorized: (() -> Unit)? = null
) {
    companion object {
        const val MAX_IMAGE_UPLOAD_BYTES = 10 * 1024 * 1024
    }

    private val normalizedRoot = apiRootUrl.trimEnd('/')
    private val v1Base = "$normalizedRoot/api/v1"
    private val deptBase = "$normalizedRoot/api/departments"
    private val engineerBase = "$normalizedRoot/api/engineers"

    fun setAuthTokenProvider(provider: () -> String?) {
        this.authTokenProvider = provider
    }

    fun setOnUnauthorizedListener(listener: (() -> Unit)?) {
        this.onUnauthorized = listener
    }

    fun buildVectorTileUrlTemplate(
        conditionFilter: String = "",
        highwayFilter: String = "",
        priorityFilter: String = "",
        networkLayer: String = "motorable",
        cacheBuster: Long = 0L
    ): String {
        val params = mutableListOf("network_layer=${enc(networkLayer)}")
        if (conditionFilter.isNotBlank()) params += "condition=${enc(conditionFilter)}"
        if (highwayFilter.isNotBlank()) params += "highway=${enc(highwayFilter)}"
        if (priorityFilter.isNotBlank()) params += "priority=${enc(priorityFilter)}"
        if (cacheBuster > 0L) params += "v=$cacheBuster"
        return "$v1Base/gis/tiles/{z}/{x}/{y}.mvt?${params.joinToString("&")}"
    }

    fun fetchRegions(
        regionType: String = "",
        parentId: String = "",
        limit: Int = 100
    ): List<AdminRegionSummary> {
        val params = mutableListOf("limit=$limit")
        if (regionType.isNotBlank()) params += "region_type=${enc(regionType)}"
        if (parentId.isNotBlank()) params += "parent_id=${enc(parentId)}"
        val data = getData("$v1Base/regions?${params.joinToString("&")}")
        val arr = data.optJSONArray("items") ?: JSONArray()
        return (0 until arr.length()).map { parseAdminRegionSummary(arr.getJSONObject(it)) }
    }

    fun fetchRegionDetail(regionId: String, includeGeometry: Boolean = true): AdminRegionSummary {
        val flag = if (includeGeometry) "1" else "0"
        val data = getData("$v1Base/regions/${enc(regionId)}?include_geometry=$flag")
        return parseAdminRegionSummary(data)
    }

    fun fetchRegionChildren(regionId: String): List<AdminRegionSummary> {
        val data = getData("$v1Base/regions/${enc(regionId)}/children")
        val arr = data.optJSONArray("items") ?: JSONArray()
        return (0 until arr.length()).map { parseAdminRegionSummary(arr.getJSONObject(it)) }
    }

    fun fetchNationalOverview(): NationalOverviewResponse {
        val data = getData("$v1Base/gis/national-overview")
        val h = data.getJSONObject("hierarchy")
        val c = data.getJSONObject("coverage")
        val r = data.getJSONObject("roads")

        val activeList = mutableListOf<AdminRegionSummary>()
        val activeArr = data.optJSONArray("active_regions") ?: JSONArray()
        for (i in 0 until activeArr.length()) {
            val item = activeArr.getJSONObject(i)
            activeList += AdminRegionSummary(
                regionId = item.getString("region_id"),
                name = item.getString("name"),
                regionType = AdminRegionType.fromWire(item.optString("region_type")),
                adminLevel = null,
                parentRegionId = null,
                countryCode = "IN",
                osmRelationId = null,
                lgdCode = null,
                lgdMatchStatus = "verified",
                verificationStatus = "verified",
                activationStatus = "active",
                activatedAt = null,
                bbox = parseBbox(item.getJSONArray("bbox")),
                intelligenceTier = RegionIntelligenceTier.ACTIVE,
                hasActiveRoads = true,
                activeSegmentCount = item.optInt("active_segment_count", 0),
                activeRoadLengthKm = item.optDouble("active_road_length_km", 0.0)
            )
        }

        val stateList = mutableListOf<StateCoverageSummary>()
        val stateArr = data.optJSONArray("states_summary") ?: JSONArray()
        for (i in 0 until stateArr.length()) {
            val st = stateArr.getJSONObject(i)
            stateList += StateCoverageSummary(
                regionId = st.getString("region_id"),
                name = st.getString("name"),
                regionType = AdminRegionType.fromWire(st.optString("region_type")),
                lgdCode = st.optString("lgd_code", "").ifEmpty { null },
                intelligenceTier = RegionIntelligenceTier.fromWire(st.optString("intelligence_tier")),
                hasActiveRoads = st.optBoolean("has_active_roads", false),
                activeSegmentCount = st.optInt("active_segment_count", 0),
                activeRoadLengthKm = st.optDouble("active_road_length_km", 0.0),
                districtCount = st.optInt("district_count", 0),
                bbox = parseBbox(st.getJSONArray("bbox"))
            )
        }

        return NationalOverviewResponse(
            hierarchy = NationalHierarchyStats(
                countries = h.getInt("countries"),
                states = h.getInt("states"),
                unionTerritories = h.getInt("union_territories"),
                statesAndUnionTerritories = h.getInt("states_and_union_territories"),
                districts = h.getInt("districts"),
                subdistricts = h.getInt("subdistricts"),
                municipalities = h.getInt("municipalities"),
                totalRegions = h.getInt("total_regions"),
                verifiedBoundaryRegions = h.getInt("verified_boundary_regions"),
                lgdVerifiedRegions = h.getInt("lgd_verified_regions")
            ),
            coverage = NationalCoverageStats(
                activatedRegionsCount = c.getInt("activated_regions_count"),
                awaitingActivationRegionsCount = c.getInt("awaiting_activation_regions_count"),
                activatedMunicipalitiesCount = c.getInt("activated_municipalities_count"),
                awaitingActivationMunicipalitiesCount = c.getInt("awaiting_activation_municipalities_count"),
                statesWithActiveIntelligence = c.getInt("states_with_active_intelligence"),
                districtsWithActiveIntelligence = c.getInt("districts_with_active_intelligence"),
                geographicAvailabilityStatesPct = c.getDouble("geographic_availability_states_pct"),
                geographicAvailabilityStatesDenominator = c.getInt("geographic_availability_states_denominator"),
                geographicVerifiedBoundariesPct = c.getDouble("geographic_verified_boundaries_pct"),
                geographicVerifiedBoundariesDenominator = c.getInt("geographic_verified_boundaries_denominator"),
                intelligenceCoverageMunicipalitiesPct = c.getDouble("intelligence_coverage_municipalities_pct"),
                intelligenceCoverageMunicipalitiesDenominator = c.getInt("intelligence_coverage_municipalities_denominator"),
                intelligenceCoverageStatesPct = c.getDouble("intelligence_coverage_states_pct"),
                intelligenceCoverageStatesDenominator = c.getInt("intelligence_coverage_states_denominator")
            ),
            roads = NationalRoadsStats(
                totalImportedSegments = r.getInt("total_imported_segments"),
                totalMonitoredLengthKm = r.getDouble("total_monitored_length_km"),
                assessedSegments = r.getInt("assessed_segments"),
                unverifiedSegments = r.getInt("unverified_segments"),
                greenSegments = r.getInt("green_segments"),
                yellowSegments = r.getInt("yellow_segments"),
                redSegments = r.getInt("red_segments"),
                totalReports = r.getInt("total_reports")
            ),
            activeRegions = activeList,
            statesSummary = stateList
        )
    }

    fun fetchCoverage(bbox: BoundingBox? = null): GisCoverageResponse {
        val qs = if (bbox != null) "?bbox=${enc(bbox.toQueryParam())}" else ""
        val data = getData("$v1Base/gis/coverage$qs")
        val arr = data.optJSONArray("active_regions") ?: JSONArray()
        val regions = mutableListOf<ActiveCoverageRegion>()
        for (i in 0 until arr.length()) {
            val item = arr.getJSONObject(i)
            regions += ActiveCoverageRegion(
                regionId = item.getString("region_id"),
                regionSlug = item.optString("region_slug", ""),
                regionName = item.getString("region_name"),
                regionType = AdminRegionType.fromWire(item.optString("region_type")),
                country = item.optString("country", "India"),
                state = item.optString("state", "").ifEmpty { null },
                coverageStatus = item.optString("coverage_status", "active"),
                roadGeometryAvailable = item.optBoolean("road_geometry_available", false),
                assessmentAvailable = item.optBoolean("assessment_available", false),
                segmentCount = item.optInt("segment_count", 0),
                assessedSegments = item.optInt("assessed_segments", 0),
                totalRoadLengthKm = item.optDouble("total_road_length_km", 0.0),
                bbox = parseBbox(item.getJSONArray("bbox"))
            )
        }
        return GisCoverageResponse(
            activeRegions = regions,
            viewportInCoverage = data.optBoolean("viewport_in_coverage", false),
            totalActiveRegions = data.optInt("total_active_regions", regions.size)
        )
    }

    fun fetchSummary(
        stateId: String = "",
        districtId: String = "",
        regionId: String = "",
        bbox: BoundingBox? = null
    ): GisSummaryResponse {
        val params = mutableListOf<String>()
        if (stateId.isNotBlank()) params += "state_id=${enc(stateId)}"
        if (districtId.isNotBlank()) params += "district_id=${enc(districtId)}"
        if (regionId.isNotBlank()) params += "region_id=${enc(regionId)}"
        if (bbox != null) params += "bbox=${enc(bbox.toQueryParam())}"
        val qs = if (params.isNotEmpty()) "?${params.joinToString("&")}" else ""
        val d = getData("$v1Base/gis/summary$qs")
        return GisSummaryResponse(
            totalSegments = d.getInt("total_segments"),
            totalRoadLengthKm = d.getDouble("total_road_length_km"),
            assessedSegments = d.getInt("assessed_segments"),
            unverifiedSegments = d.getInt("unverified_segments"),
            greenSegments = d.getInt("green_segments"),
            yellowSegments = d.getInt("yellow_segments"),
            redSegments = d.getInt("red_segments"),
            highPrioritySegments = d.getInt("high_priority_segments"),
            totalReports = d.getInt("total_reports")
        )
    }

    fun searchRoadSegments(
        query: String,
        stateId: String = "",
        districtId: String = "",
        regionId: String = "",
        conditionFilter: String = "",
        highwayFilter: String = "",
        priorityFilter: String = "",
        userLat: Double? = null,
        userLon: Double? = null,
        limit: Int = 25
    ): RoadSearchResponse {
        val params = mutableListOf("q=${enc(query)}", "limit=$limit", "group_by=corridor")
        if (stateId.isNotBlank()) params += "state_id=${enc(stateId)}"
        if (districtId.isNotBlank()) params += "district_id=${enc(districtId)}"
        if (regionId.isNotBlank()) params += "region_id=${enc(regionId)}"
        if (conditionFilter.isNotBlank()) params += "condition=${enc(conditionFilter)}"
        if (highwayFilter.isNotBlank()) params += "highway=${enc(highwayFilter)}"
        if (priorityFilter.isNotBlank()) params += "priority=${enc(priorityFilter)}"
        if (userLat != null && userLon != null) {
            params += "lat=$userLat"
            params += "lon=$userLon"
        }
        val data = getData("$v1Base/road-segments/search?${params.joinToString("&")}")
        val arr = data.optJSONArray("items") ?: JSONArray()
        val items = mutableListOf<RoadSearchResultItem>()
        for (i in 0 until arr.length()) {
            val it = arr.getJSONObject(i)
            val portionsArr = it.optJSONArray("portions") ?: JSONArray()
            val portions = (0 until portionsArr.length()).map { pi ->
                val p = portionsArr.getJSONObject(pi)
                RoadSearchPortion(
                    bbox = parseBbox(p.getJSONArray("bbox")),
                    center = parsePoint(p.getJSONArray("center")),
                    segmentCount = p.optInt("segment_count", 0),
                    segmentIds = parseStringList(p.optJSONArray("segment_ids"))
                )
            }
            val jurisActive = if (it.has("jurisdiction_active")) {
                it.optBoolean("jurisdiction_active", false)
            } else {
                it.optBoolean("srams_intelligence_available", false)
            }
            val assessObj = it.optJSONObject("assessment_summary")
            val assessSummary = if (assessObj != null) {
                RoadAssessmentSummary(
                    assessedSegments = assessObj.optInt("assessed_segments", 0),
                    unassessedSegments = assessObj.optInt("unassessed_segments", 0),
                    totalSegments = assessObj.optInt("total_segments", 0),
                    status = assessObj.optString("status", "unassessed")
                )
            } else {
                null
            }
            items += RoadSearchResultItem(
                resultType = it.optString("result_type", "corridor"),
                segmentId = it.getString("segment_id"),
                representativeSegmentId = it.optString("representative_segment_id", "").ifEmpty { null },
                segmentIds = parseStringList(it.optJSONArray("segment_ids")),
                segmentCount = it.optInt("segment_count", 1),
                roadName = it.optString("road_name", "").ifEmpty { null },
                displayTitle = it.optString("display_title", it.optString("road_name", "")),
                altName = it.optString("alt_name", "").ifEmpty { null },
                nameMr = it.optString("name_mr", "").ifEmpty { null },
                roadRef = it.optString("road_ref", "").ifEmpty { null },
                highway = it.getString("highway"),
                condition = RoadCondition.fromWire(it.optString("condition")),
                maintenancePriority = MaintenancePriority.fromWire(it.optString("maintenance_priority")),
                segmentLengthM = it.optDouble("segment_length_m", 0.0),
                bbox = parseBbox(it.getJSONArray("bbox")),
                portions = portions,
                hasDisconnectedPortions = it.optBoolean("has_disconnected_portions", false),
                center = parsePoint(it.getJSONArray("center")),
                distanceKm = if (it.isNull("distance_km")) null else it.optDouble("distance_km"),
                stateName = it.optString("state_name", "").ifEmpty { null },
                districtName = it.optString("district_name", "").ifEmpty { null },
                municipalityName = it.optString("municipality_name", "").ifEmpty { null },
                locality = it.optString("locality", "").ifEmpty { null },
                primaryOsmWayId = it.optLong("primary_osm_way_id", 0L),
                sramsIntelligenceAvailable = jurisActive,
                matchedVia = parseStringList(it.optJSONArray("matched_via")),
                roadExistsInDb = it.optBoolean("road_exists_in_db", true),
                jurisdictionActive = jurisActive,
                jurisdictionStatus = it.optString("jurisdiction_status", if (jurisActive) "active" else "inactive"),
                assessmentAvailable = it.optBoolean("assessment_available", false),
                assessmentSummary = assessSummary
            )
        }
        val locObj = data.optJSONObject("location_context")
        val locContext = if (locObj != null) {
            SearchLocationContext(
                query = locObj.optString("query", ""),
                matched = locObj.optBoolean("matched", false),
                regionId = locObj.optString("region_id", "").ifEmpty { null },
                regionName = locObj.optString("region_name", "").ifEmpty { null },
                regionType = locObj.optString("region_type", "").ifEmpty { null },
                activationStatus = locObj.optString("activation_status", "").ifEmpty { null },
                hasImportedRoads = locObj.optBoolean("has_imported_roads", false)
            )
        } else {
            null
        }
        return RoadSearchResponse(
            items = items,
            totalGroups = data.optInt("total_groups", items.size),
            limit = data.optInt("limit", limit),
            offset = data.optInt("offset", 0),
            groupBy = data.optString("group_by", "corridor"),
            searchMode = SearchMode.fromWire(data.optString("search_mode")),
            authorizedJurisdiction = data.optString("authorized_jurisdiction", "").ifEmpty { null },
            authorizedRegionIds = parseStringList(data.optJSONArray("authorized_region_ids")),
            jurisdictionUnmappedInGis = data.optBoolean("jurisdiction_unmapped_in_gis", false),
            searchStatus = SearchStatus.fromWire(data.optString("search_status", if (items.isNotEmpty()) "matches_found" else "no_matching_roads_in_db")),
            searchScope = data.optString("search_scope", "national"),
            locationContext = locContext,
            gpsRankingApplied = data.optBoolean("gps_ranking_applied", false),
            gpsOverriddenByExplicitLocation = data.optBoolean("gps_overridden_by_explicit_location", false),
            activeRegionOnlyFilter = data.optBoolean("active_region_only_filter", false)
        )
    }

    fun fetchRoadSegmentsByIdsGeoJson(segmentIds: List<String>, limit: Int = 500): String {
        val cleanIds = segmentIds.map { it.trim() }.filter { it.isNotEmpty() }.take(limit)
        if (cleanIds.isEmpty()) {
            return JSONObject().put("type", "FeatureCollection").put("features", JSONArray()).toString()
        }
        val data = if (cleanIds.size > 40) {
            val body = JSONObject()
                .put("segment_ids", JSONArray(cleanIds))
                .put("limit", limit)
                .toString()
            requestJsonData("POST", "$v1Base/road-segments/batch", body)
        } else {
            getData("$v1Base/road-segments?segment_ids=${enc(cleanIds.joinToString(","))}&limit=$limit")
        }
        return data.toString()
    }

    fun fetchRoadSegmentDetail(segmentId: String): RoadSegmentDetailResponse {
        val data = getData("$v1Base/road-segments/${enc(segmentId)}")
        val feat = data.getJSONObject("segment")
        val p = feat.getJSONObject("properties")
        val jurisActive = p.optBoolean("jurisdiction_active", data.optBoolean("jurisdiction_active", false))
        val jurisStatus = p.optString("jurisdiction_status", data.optString("jurisdiction_status", if (jurisActive) "active" else "inactive"))
        val assessAvail = p.optBoolean("assessment_available", data.optBoolean("assessment_available", false))
        val props = RoadSegmentProperties(
            segmentId = p.getString("segment_id"),
            segmentKey = p.optString("segment_key", ""),
            roadName = p.optString("road_name", "").ifEmpty { null },
            roadRef = p.optString("road_ref", "").ifEmpty { null },
            highway = p.getString("highway"),
            networkLayer = p.optString("network_layer", "motorable"),
            surface = p.optString("surface", "").ifEmpty { null },
            lanes = if (p.isNull("lanes")) null else p.optInt("lanes"),
            segmentLengthM = p.optDouble("segment_length_m", 0.0),
            condition = RoadCondition.fromWire(p.optString("condition")),
            assessmentStatus = p.optString("assessment_status", "unverified"),
            reportCount = p.optInt("report_count", 0),
            maintenancePriority = MaintenancePriority.fromWire(p.optString("maintenance_priority")),
            primaryOsmWayId = p.optLong("primary_osm_way_id", 0L),
            stateName = p.optString("state_name", "").ifEmpty { null },
            districtName = p.optString("district_name", "").ifEmpty { null },
            municipalityName = p.optString("municipality_name", "").ifEmpty { null },
            nameMr = p.optString("name_mr", "").ifEmpty { null },
            altName = p.optString("alt_name", "").ifEmpty { null },
            jurisdictionActive = jurisActive,
            jurisdictionStatus = jurisStatus,
            sramsIntelligenceAvailable = jurisActive,
            assessmentAvailable = assessAvail
        )
        val assessArr = data.optJSONArray("assessments") ?: JSONArray()
        val assessments = (0 until assessArr.length()).map { i ->
            val a = assessArr.getJSONObject(i)
            RoadAssessmentItem(
                assessmentId = a.getString("assessment_id"),
                condition = RoadCondition.fromWire(a.optString("condition")),
                assessmentStatus = a.optString("assessment_status", ""),
                evidenceCount = a.optInt("evidence_count", 0),
                uniqueDamageCount = a.optInt("unique_damage_count", 0),
                priorityScore = if (a.isNull("priority_score")) null else a.optDouble("priority_score"),
                maintenancePriority = MaintenancePriority.fromWire(a.optString("maintenance_priority")),
                assessedAt = a.optString("assessed_at", "")
            )
        }
        val srcArr = data.optJSONArray("sources") ?: JSONArray()
        val sources = (0 until srcArr.length()).map { i ->
            srcArr.getJSONObject(i).getLong("osm_way_id")
        }
        val maintArr = data.optJSONArray("maintenance_actions") ?: JSONArray()
        val maintenanceActions = (0 until maintArr.length()).map { i -> parseMaintenanceAction(maintArr.getJSONObject(i)) }
        return RoadSegmentDetailResponse(
            segmentProperties = props,
            rawGeoJsonGeometry = feat.getJSONObject("geometry").toString(),
            assessments = assessments,
            sourceWayIds = sources,
            maintenanceActions = maintenanceActions,
            jurisdictionActive = jurisActive,
            jurisdictionStatus = jurisStatus,
            sramsIntelligenceAvailable = jurisActive,
            assessmentAvailable = assessAvail
        )
    }

    fun fetchSegmentReports(segmentId: String, limit: Int = 25): List<CitizenReportItem> {
        val data = getData("$v1Base/road-segments/${enc(segmentId)}/reports?limit=$limit")
        val arr = data.optJSONArray("items") ?: JSONArray()
        return (0 until arr.length()).map { i ->
            val r = arr.getJSONObject(i)
            CitizenReportItem(
                reportId = r.getString("report_id"),
                segmentId = segmentId,
                latitude = r.getDouble("latitude"),
                longitude = r.getDouble("longitude"),
                locationAccuracyM = if (r.isNull("location_accuracy_m")) null else r.optDouble("location_accuracy_m"),
                issueType = r.optString("issue_type", "").ifEmpty { null },
                description = r.optString("description", "").ifEmpty { null },
                matchingStatus = r.optString("matching_status", ""),
                processingStatus = r.optString("processing_status", ""),
                privacyStatus = r.optString("privacy_status", ""),
                facesDetected = r.optInt("faces_detected", 0),
                platesDetected = r.optInt("plates_detected", 0),
                processedImageStorageKey = r.optString("processed_image_storage_key", "").ifEmpty { null },
                submittedAt = r.optString("submitted_at", ""),
                aiDetections = parseAiDetections(r.optJSONArray("ai_detections"))
            )
        }
    }

    fun fetchCitizenReport(reportId: String): CitizenReportItem {
        val r = getData("$v1Base/reports/${enc(reportId)}")
        return CitizenReportItem(
            reportId = r.getString("report_id"),
            segmentId = r.optString("segment_id", "").ifEmpty { null },
            latitude = r.getDouble("latitude"),
            longitude = r.getDouble("longitude"),
            locationAccuracyM = if (r.isNull("location_accuracy_m")) null else r.optDouble("location_accuracy_m"),
            issueType = r.optString("issue_type", "").ifEmpty { null },
            description = r.optString("description", "").ifEmpty { null },
            matchingStatus = r.optString("matching_status", ""),
            processingStatus = r.optString("processing_status", "received"),
            privacyStatus = r.optString("privacy_status", ""),
            facesDetected = r.optInt("faces_detected", 0),
            platesDetected = r.optInt("plates_detected", 0),
            processedImageStorageKey = r.optString("processed_image_storage_key", "").ifEmpty { null },
            submittedAt = r.optString("submitted_at", ""),
            aiDetections = parseAiDetections(r.optJSONArray("ai_detections"))
        )
    }

    fun getReportPreviewUrl(reportId: String): String =
        "$v1Base/reports/${enc(reportId)}/preview"

    fun getMaintenanceEvidenceUrl(actionId: String): String =
        "$v1Base/maintenance/${enc(actionId)}/evidence"

    fun fetchMaintenanceQueue(
        workStatus: WorkStatus? = null,
        limit: Int = 25,
        offset: Int = 0
    ): MaintenanceQueueResponse {
        val params = mutableListOf("limit=$limit", "offset=$offset")
        if (workStatus != null) params += "work_status=${enc(workStatus.wireValue)}"
        val data = getData("$v1Base/gis/maintenance?${params.joinToString("&")}")
        val arr = data.optJSONArray("items") ?: JSONArray()
        val items = (0 until arr.length()).map { parseMaintenanceAction(arr.getJSONObject(it)) }
        return MaintenanceQueueResponse(
            items = items,
            total = data.optInt("total", items.size),
            limit = data.optInt("limit", limit),
            offset = data.optInt("offset", offset),
            authorizedJurisdiction = data.optString("authorized_jurisdiction", "").ifEmpty { null }
        )
    }

    private fun validateUploadSize(bytes: ByteArray?) {
        if (bytes != null && bytes.size > MAX_IMAGE_UPLOAD_BYTES) {
            throw SramsGisApiException(
                413,
                ApiErrorDetail(
                    code = "IMAGE_TOO_LARGE",
                    message = "Image exceeds ${MAX_IMAGE_UPLOAD_BYTES / (1024 * 1024)} MB limit."
                )
            )
        }
    }

    fun submitCitizenReport(
        latitude: Double,
        longitude: Double,
        locationAccuracyM: Double? = null,
        cameraBearingDeg: Double? = null,
        capturedAt: String? = null,
        issueType: CitizenIssueType = CitizenIssueType.POTHOLE,
        description: String = "",
        imageJpegBytes: ByteArray? = null,
        imageFileName: String = "road_report.jpg"
    ): CitizenReportSubmitResult {
        validateUploadSize(imageJpegBytes)
        val data = if (imageJpegBytes != null && imageJpegBytes.isNotEmpty()) {
            val boundary = "SramsBoundary-${UUID.randomUUID()}"
            val bodyBytes = buildMultipartReportBody(
                boundary = boundary,
                latitude = latitude,
                longitude = longitude,
                locationAccuracyM = locationAccuracyM,
                cameraBearingDeg = cameraBearingDeg,
                capturedAt = capturedAt,
                issueType = issueType,
                description = description,
                imageJpegBytes = imageJpegBytes,
                imageFileName = imageFileName
            )
            val resp = transport.requestRaw(
                method = "POST",
                url = "$v1Base/reports",
                headers = mapOf("Accept" to "application/json"),
                contentType = "multipart/form-data; boundary=$boundary",
                rawBody = bodyBytes
            )
            val root = JSONObject(resp.body.ifBlank { "{}" })
            if (resp.statusCode !in 200..299 || !root.optBoolean("success", false)) {
                throw toApiException(resp.statusCode, root)
            }
            root.getJSONObject("data")
        } else {
            val payload = JSONObject()
                .put("latitude", latitude)
                .put("longitude", longitude)
                .put("issue_type", issueType.wireValue)
            if (locationAccuracyM != null) payload.put("location_accuracy_m", locationAccuracyM)
            if (cameraBearingDeg != null) payload.put("camera_bearing_deg", cameraBearingDeg)
            if (!capturedAt.isNullOrBlank()) payload.put("captured_at", capturedAt)
            if (description.isNotBlank()) payload.put("description", description.trim())
            requestJsonData("POST", "$v1Base/reports", payload.toString())
        }

        return CitizenReportSubmitResult(
            reportId = data.getString("report_id"),
            segmentId = data.optString("segment_id", "").ifEmpty { null },
            matchingStatus = data.optString("matching_status", ""),
            matchDistanceM = if (data.isNull("match_distance_m")) null else data.optDouble("match_distance_m"),
            issueType = data.optString("issue_type", "").ifEmpty { null },
            duplicateGroupId = data.optString("duplicate_group_id", ""),
            duplicateOfReportId = data.optString("duplicate_of_report_id", "").ifEmpty { null },
            privacyStatus = data.optString("privacy_status", ""),
            facesDetected = data.optInt("faces_detected", 0),
            platesDetected = data.optInt("plates_detected", 0),
            processedImageStorageKey = data.optString("processed_image_storage_key", "").ifEmpty { null },
            aiStatus = data.optString("ai_status", "").ifEmpty { null },
            aiDetections = parseAiDetections(data.optJSONArray("ai_detections"))
        )
    }

    fun submitRoadInspection(
        segmentId: String,
        condition: RoadCondition,
        maintenancePriority: MaintenancePriority? = null,
        workStatus: WorkStatus = WorkStatus.SCHEDULED,
        scheduledDate: String? = null,
        inspectionNotes: String = "",
        evidenceJpegBytes: ByteArray? = null,
        evidenceFileName: String = "inspection_evidence.jpg"
    ): JSONObject {
        validateUploadSize(evidenceJpegBytes)
        val url = "$v1Base/road-segments/${enc(segmentId)}/inspections"
        if (evidenceJpegBytes != null && evidenceJpegBytes.isNotEmpty()) {
            val boundary = "SramsBoundary-${UUID.randomUUID()}"
            val out = ByteArrayOutputStream()
            fun addText(name: String, value: String) {
                out.write("--$boundary\r\n".toByteArray(StandardCharsets.UTF_8))
                out.write("Content-Disposition: form-data; name=\"$name\"\r\n\r\n".toByteArray(StandardCharsets.UTF_8))
                out.write("$value\r\n".toByteArray(StandardCharsets.UTF_8))
            }
            addText("condition", condition.wireValue)
            addText("work_status", workStatus.wireValue)
            if (maintenancePriority != null && maintenancePriority != MaintenancePriority.UNASSESSED) {
                addText("maintenance_priority", maintenancePriority.wireValue)
            }
            if (!scheduledDate.isNullOrBlank()) addText("scheduled_date", scheduledDate.trim())
            if (inspectionNotes.isNotBlank()) addText("inspection_notes", inspectionNotes.trim())
            out.write("--$boundary\r\n".toByteArray(StandardCharsets.UTF_8))
            out.write("Content-Disposition: form-data; name=\"image\"; filename=\"$evidenceFileName\"\r\n".toByteArray(StandardCharsets.UTF_8))
            out.write("Content-Type: image/jpeg\r\n\r\n".toByteArray(StandardCharsets.UTF_8))
            out.write(evidenceJpegBytes)
            out.write("\r\n--$boundary--\r\n".toByteArray(StandardCharsets.UTF_8))
            val headers = mutableMapOf("Accept" to "application/json")
            val token = authTokenProvider.invoke()?.trim().orEmpty()
            if (token.isNotEmpty()) headers["Authorization"] = "Bearer $token"
            val resp = transport.requestRaw(
                method = "POST",
                url = url,
                headers = headers,
                contentType = "multipart/form-data; boundary=$boundary",
                rawBody = out.toByteArray()
            )
            val root = JSONObject(resp.body.ifBlank { "{}" })
            if (resp.statusCode !in 200..299 || !root.optBoolean("success", false)) {
                throw toApiException(resp.statusCode, root)
            }
            return root.getJSONObject("data")
        }

        val payload = JSONObject()
            .put("condition", condition.wireValue)
            .put("work_status", workStatus.wireValue)
        if (maintenancePriority != null && maintenancePriority != MaintenancePriority.UNASSESSED) {
            payload.put("maintenance_priority", maintenancePriority.wireValue)
        }
        if (!scheduledDate.isNullOrBlank()) payload.put("scheduled_date", scheduledDate.trim())
        if (inspectionNotes.isNotBlank()) payload.put("inspection_notes", inspectionNotes.trim())
        return requestJsonData("POST", url, payload.toString())
    }

    fun updateRoadMaintenance(
        segmentId: String,
        workStatus: WorkStatus,
        maintenancePriority: MaintenancePriority? = null,
        assignedEngineerCode: String? = null,
        scheduledDate: String? = null,
        inspectionNotes: String = ""
    ): JSONObject {
        val payload = JSONObject().put("work_status", workStatus.wireValue)
        if (maintenancePriority != null && maintenancePriority != MaintenancePriority.UNASSESSED) {
            payload.put("maintenance_priority", maintenancePriority.wireValue)
        }
        if (!assignedEngineerCode.isNullOrBlank()) payload.put("assigned_engineer_code", assignedEngineerCode.trim())
        if (!scheduledDate.isNullOrBlank()) payload.put("scheduled_date", scheduledDate.trim())
        if (inspectionNotes.isNotBlank()) payload.put("inspection_notes", inspectionNotes.trim())
        return requestJsonData("PATCH", "$v1Base/road-segments/${enc(segmentId)}/maintenance", payload.toString())
    }

    /**
     * Genuine Department Administrator authentication (/api/departments/login).
     */
    fun loginDepartmentAdmin(
        departmentId: String,
        administrationId: String,
        password: String
    ): DepartmentAuthSession {
        val payload = JSONObject()
            .put("department_id", departmentId.trim())
            .put("administration_id", administrationId.trim())
            .put("password", password)
            .toString()
        val resp = transport.request(
            method = "POST",
            url = "$deptBase/login",
            headers = mapOf("Accept" to "application/json"),
            jsonBody = payload
        )
        val root = JSONObject(resp.body.ifBlank { "{}" })
        if (resp.statusCode !in 200..299 || !root.optBoolean("success", false)) {
            throw toApiException(resp.statusCode, root)
        }
        return DepartmentAuthSession(
            token = root.getString("token"),
            expiresIn = root.optLong("expires_in", 28_800L),
            principal = parsePrincipal(root.getJSONObject("principal"))
        )
    }

    /**
     * Genuine Municipal Civil Engineer authentication (/api/engineers/login).
     */
    fun loginCivilEngineer(identifier: String, password: String): CivilEngineerAuthSession {
        val payload = JSONObject()
            .put("identifier", identifier.trim())
            .put("password", password)
            .toString()
        val resp = transport.request(
            method = "POST",
            url = "$engineerBase/login",
            headers = mapOf("Accept" to "application/json"),
            jsonBody = payload
        )
        val root = JSONObject(resp.body.ifBlank { "{}" })
        if (resp.statusCode !in 200..299 || !root.optBoolean("success", false)) {
            throw toApiException(resp.statusCode, root)
        }
        return CivilEngineerAuthSession(
            token = root.getString("token"),
            expiresIn = root.optLong("expires_in", 28_800L),
            principal = parseEngineerPrincipal(root.getJSONObject("principal"))
        )
    }

    fun logoutSession(roleType: AuthRoleType) {
        val token = authTokenProvider.invoke()?.trim().orEmpty()
        if (token.isEmpty()) return
        val url = if (roleType == AuthRoleType.CIVIL_ENGINEER) "$engineerBase/logout" else "$deptBase/logout"
        transport.request(
            method = "POST",
            url = url,
            headers = mapOf("Accept" to "application/json", "Authorization" to "Bearer $token")
        )
    }

    private fun getData(url: String): JSONObject {
        val headers = mutableMapOf("Accept" to "application/json")
        val token = authTokenProvider.invoke()?.trim().orEmpty()
        if (token.isNotEmpty()) {
            headers["Authorization"] = "Bearer $token"
        }
        val resp = transport.request(method = "GET", url = url, headers = headers)
        val root = JSONObject(resp.body.ifBlank { "{}" })
        if (resp.statusCode !in 200..299 || !root.optBoolean("success", false)) {
            throw toApiException(resp.statusCode, root)
        }
        return root.getJSONObject("data")
    }

    private fun requestJsonData(method: String, url: String, jsonBody: String): JSONObject {
        val headers = mutableMapOf("Accept" to "application/json")
        val token = authTokenProvider.invoke()?.trim().orEmpty()
        if (token.isNotEmpty()) {
            headers["Authorization"] = "Bearer $token"
        }
        val resp = transport.request(method = method, url = url, headers = headers, jsonBody = jsonBody)
        val root = JSONObject(resp.body.ifBlank { "{}" })
        if (resp.statusCode !in 200..299 || !root.optBoolean("success", false)) {
            throw toApiException(resp.statusCode, root)
        }
        return root.getJSONObject("data")
    }

    private fun buildMultipartReportBody(
        boundary: String,
        latitude: Double,
        longitude: Double,
        locationAccuracyM: Double?,
        cameraBearingDeg: Double?,
        capturedAt: String?,
        issueType: CitizenIssueType,
        description: String,
        imageJpegBytes: ByteArray,
        imageFileName: String
    ): ByteArray {
        val out = ByteArrayOutputStream()
        fun addText(name: String, value: String) {
            out.write("--$boundary\r\n".toByteArray(StandardCharsets.UTF_8))
            out.write("Content-Disposition: form-data; name=\"$name\"\r\n\r\n".toByteArray(StandardCharsets.UTF_8))
            out.write("$value\r\n".toByteArray(StandardCharsets.UTF_8))
        }
        addText("latitude", latitude.toString())
        addText("longitude", longitude.toString())
        addText("issue_type", issueType.wireValue)
        if (locationAccuracyM != null) addText("location_accuracy_m", locationAccuracyM.toString())
        if (cameraBearingDeg != null) addText("camera_bearing_deg", cameraBearingDeg.toString())
        if (!capturedAt.isNullOrBlank()) addText("captured_at", capturedAt)
        if (description.isNotBlank()) addText("description", description.trim())

        out.write("--$boundary\r\n".toByteArray(StandardCharsets.UTF_8))
        out.write(
            "Content-Disposition: form-data; name=\"image\"; filename=\"$imageFileName\"\r\n".toByteArray(StandardCharsets.UTF_8)
        )
        out.write("Content-Type: image/jpeg\r\n\r\n".toByteArray(StandardCharsets.UTF_8))
        out.write(imageJpegBytes)
        out.write("\r\n--$boundary--\r\n".toByteArray(StandardCharsets.UTF_8))
        return out.toByteArray()
    }

    private fun parseMaintenanceAction(m: JSONObject): MaintenanceActionItem =
        MaintenanceActionItem(
            actionId = m.getString("action_id"),
            segmentId = m.optString("segment_id", "").ifEmpty { null },
            roadName = m.optString("road_name", "").ifEmpty { null },
            roadRef = m.optString("road_ref", "").ifEmpty { null },
            highway = m.optString("highway", "").ifEmpty { null },
            actorRole = m.optString("actor_role", ""),
            actorId = m.optString("actor_id", ""),
            previousCondition = m.optString("previous_condition", "").ifEmpty { null }?.let { RoadCondition.fromWire(it) },
            newCondition = RoadCondition.fromWire(m.optString("new_condition")),
            previousPriority = m.optString("previous_priority", "").ifEmpty { null }?.let { MaintenancePriority.fromWire(it) },
            newPriority = MaintenancePriority.fromWire(m.optString("new_priority")),
            workStatus = WorkStatus.fromWire(m.optString("work_status")),
            assignedEngineerCode = m.optString("assigned_engineer_code", "").ifEmpty { null },
            scheduledDate = m.optString("scheduled_date", "").ifEmpty { null },
            inspectionNotes = m.optString("inspection_notes", "").ifEmpty { null },
            evidenceRedactedKey = m.optString("evidence_redacted_key", "").ifEmpty { null },
            evidencePrivacyStatus = m.optString("evidence_privacy_status", "").ifEmpty { null },
            createdAt = m.optString("created_at", "").ifEmpty { null }
        )

    private fun toApiException(status: Int, root: JSONObject): SramsGisApiException {
        if (status == 401) {
            onUnauthorized?.invoke()
        }
        val err = root.optJSONObject("error")
        return SramsGisApiException(
            statusCode = status,
            errorDetail = ApiErrorDetail(
                code = err?.optString("code", "GIS_ERROR") ?: "GIS_ERROR",
                message = err?.optString("message", "Request failed (HTTP $status).") ?: "Request failed."
            )
        )
    }

    private fun parseAdminRegionSummary(item: JSONObject): AdminRegionSummary =
        AdminRegionSummary(
            regionId = item.getString("region_id"),
            name = item.getString("name"),
            regionType = AdminRegionType.fromWire(item.optString("region_type")),
            adminLevel = if (item.isNull("admin_level")) null else item.optInt("admin_level"),
            parentRegionId = item.optString("parent_region_id", "").ifEmpty { null },
            countryCode = item.optString("country_code", "IN"),
            osmRelationId = if (item.isNull("osm_relation_id")) null else item.optLong("osm_relation_id"),
            lgdCode = item.optString("lgd_code", "").ifEmpty { null },
            lgdMatchStatus = item.optString("lgd_match_status", "unmapped"),
            verificationStatus = item.optString("verification_status", "unverified"),
            activationStatus = item.optString("activation_status", "inactive"),
            activatedAt = item.optString("activated_at", "").ifEmpty { null },
            bbox = parseBbox(item.getJSONArray("bbox")),
            intelligenceTier = RegionIntelligenceTier.fromWire(item.optString("intelligence_tier")),
            intelligenceLabel = item.optString("intelligence_label", ""),
            hasActiveRoads = item.optBoolean("has_active_roads", false),
            activeSegmentCount = item.optInt("active_segment_count", 0),
            activeRoadLengthKm = item.optDouble("active_road_length_km", 0.0),
            rawGeoJsonGeometry = item.optJSONObject("geometry")?.toString()
        )

    private fun parsePrincipal(p: JSONObject): DepartmentAdminPrincipal =
        DepartmentAdminPrincipal(
            departmentId = p.getString("department_id"),
            administrationId = p.getString("administration_id"),
            role = p.getString("role"),
            adminNumber = p.optInt("admin_number", 1),
            departmentName = p.getString("department_name"),
            stateCode = p.optString("state_code", ""),
            stateName = p.optString("state_name", ""),
            districtId = p.optString("district_id", ""),
            districtName = p.optString("district_name", ""),
            governingBodyId = p.optString("governing_body_id", ""),
            governingBodyName = p.optString("governing_body_name", ""),
            governingBodyType = p.optString("governing_body_type", ""),
            scopeLevel = p.optString("scope_level", "unmapped"),
            authorizedRegionIds = parseStringList(p.optJSONArray("authorized_region_ids"))
        )

    private fun parseEngineerPrincipal(p: JSONObject): CivilEngineerPrincipal =
        CivilEngineerPrincipal(
            engineerId = p.getString("engineer_id"),
            engineerCode = p.getString("engineer_code"),
            fullName = p.getString("full_name"),
            email = p.getString("email"),
            designation = p.getString("designation"),
            departmentId = p.getString("department_id"),
            departmentName = p.getString("department_name"),
            stateCode = p.optString("state_code", ""),
            stateName = p.optString("state_name", ""),
            districtId = p.optString("district_id", ""),
            districtName = p.optString("district_name", ""),
            governingBodyId = p.optString("governing_body_id", ""),
            governingBodyName = p.optString("governing_body_name", ""),
            scopeLevel = p.optString("scope_level", "unmapped"),
            authorizedRegionIds = parseStringList(p.optJSONArray("authorized_region_ids"))
        )

    private fun parseAiDetections(arr: JSONArray?): List<AiDetectionItem> {
        if (arr == null) return emptyList()
        return (0 until arr.length()).map { idx ->
            val d = arr.getJSONObject(idx)
            AiDetectionItem(
                detectionId = d.optString("detection_id", "").ifEmpty { null },
                damageType = d.optString("damage_type", "unknown"),
                severity = d.optString("severity", "moderate"),
                confidence = d.optDouble("confidence", 0.0),
                modelVersion = d.optString("model_version", "yolov8s-rdd2022")
            )
        }
    }

    private fun parseBbox(arr: JSONArray): BoundingBox =
        BoundingBox(arr.getDouble(0), arr.getDouble(1), arr.getDouble(2), arr.getDouble(3))

    private fun parsePoint(arr: JSONArray): GeoPoint =
        GeoPoint(arr.getDouble(0), arr.getDouble(1))

    private fun parseStringList(arr: JSONArray?): List<String> {
        if (arr == null) return emptyList()
        return (0 until arr.length()).map { arr.getString(it) }
    }

    private fun enc(value: String): String = URLEncoder.encode(value, StandardCharsets.UTF_8)
}
