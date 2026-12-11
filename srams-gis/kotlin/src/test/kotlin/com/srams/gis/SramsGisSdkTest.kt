package com.srams.gis

import com.srams.gis.android.MapLibreSramsAdapter
import com.srams.gis.android.SramsMapInteractionListener
import com.srams.gis.contracts.AuthRoleImplementationStatus
import com.srams.gis.contracts.AuthRoleType
import com.srams.gis.contracts.CitizenIssueType
import com.srams.gis.contracts.RoadCondition
import com.srams.gis.contracts.SearchMode
import com.srams.gis.contracts.SramsPlatformRole
import com.srams.gis.contracts.TileProviderMode
import com.srams.gis.contracts.WorkStatus
import com.srams.gis.core.GpsLocationReading
import com.srams.gis.core.SramsLocationBridge
import com.srams.gis.core.SramsTileProviderManager
import com.srams.gis.sdk.HttpResponseData
import com.srams.gis.sdk.SramsGisApiException
import com.srams.gis.sdk.SramsGisClient
import com.srams.gis.sdk.SramsHttpTransport
import org.json.JSONObject
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class SramsGisSdkTest {
    @Test
    fun tileFallbackTripsAfterBoundedErrorsWithoutInfiniteLoop() {
        val primary = SramsTileProviderManager.resolveConfig(
            provider = "maptiler",
            mapTilerApiKey = "test-key"
        )
        var state = SramsTileProviderManager.createRuntimeState(primary)
        assertEquals(TileProviderMode.PRIMARY, state.mode)

        repeat(SramsTileProviderManager.MAX_PRIMARY_TILE_ERRORS) {
            state = SramsTileProviderManager.onTileError(state)
        }
        assertEquals(TileProviderMode.RUNTIME_FALLBACK, state.mode)
        assertEquals("osm", state.activeConfig.providerId)

        repeat(SramsTileProviderManager.MAX_FALLBACK_TILE_ERRORS) {
            state = SramsTileProviderManager.onTileError(state)
        }
        assertEquals(TileProviderMode.UNAVAILABLE, state.mode)
        assertEquals(state, SramsTileProviderManager.onTileError(state))
    }

    @Test
    fun authCapabilitiesReflectImplementedStaffAndCitizenReporting() {
        assertEquals(AuthRoleImplementationStatus.IMPLEMENTED, SramsPlatformRole.ADMINISTRATION.capabilityStatus)
        assertEquals(AuthRoleImplementationStatus.IMPLEMENTED, SramsPlatformRole.CIVIL_ENGINEER.capabilityStatus)
        assertEquals(
            AuthRoleImplementationStatus.PUBLIC_MAP_AND_ANONYMOUS_REPORTING,
            SramsPlatformRole.CITIZEN.capabilityStatus
        )
    }

    @Test
    fun locationBridgeValidatesWgs84ReadingsAndDistances() {
        assertTrue(SramsLocationBridge.isUsableForRoadMatch(GpsLocationReading(18.5204, 73.8567, 12.0)))
        assertFalse(SramsLocationBridge.isUsableForRoadMatch(GpsLocationReading(18.5204, 73.8567, 120.0)))
        assertFalse(SramsLocationBridge.isUsableForRoadMatch(GpsLocationReading(95.0, 73.8567, 5.0)))
        val distM = SramsLocationBridge.haversineDistanceMeters(18.5204, 73.8567, 18.5214, 73.8567)
        assertTrue(distM in 100.0..125.0)
    }

    @Test
    fun sdkSearchAuthReportingAndMapLibreAdapterBuildValidContracts() {
        val calls = mutableListOf<String>()
        var currentToken = ""
        val mockTransport = object : SramsHttpTransport {
            override fun request(
                method: String,
                url: String,
                headers: Map<String, String>,
                jsonBody: String?
            ): HttpResponseData {
                calls += "$method $url"
                if (url.contains("/api/v1/road-segments/search")) {
                    assertTrue(url.contains("NH+48") || url.contains("NH%2048"))
                    return HttpResponseData(
                        200,
                        """{"success":true,"data":{"items":[],"total_groups":0,"limit":25,"offset":0,"group_by":"corridor","search_mode":"civilian_location_aware"}}"""
                    )
                }
                if (url.endsWith("/api/engineers/login")) {
                    return HttpResponseData(
                        200,
                        """{"success":true,"token":"eng-jwt-1","expires_in":28800,"principal":{"role_type":"civil_engineer","engineer_id":"e1","engineer_code":"ENG-MHPN000001-001","full_name":"Asha","email":"asha@pmc.test","designation":"Engineer","department_id":"MHPN000001","department_name":"PMC","governing_body_name":"Pune Municipal Corporation","scope_level":"municipality","authorized_region_ids":["reg-pmc"]}}"""
                    )
                }
                if (url.endsWith("/inspections")) {
                    assertEquals("Bearer eng-jwt-1", headers["Authorization"])
                    return HttpResponseData(
                        201,
                        """{"success":true,"data":{"segment_id":"seg-9","condition":"red","maintenance_priority":"high"}}"""
                    )
                }
                if (url.contains("/gis/maintenance")) {
                    return HttpResponseData(
                        200,
                        """{"success":true,"data":{"items":[{"action_id":"act-1","segment_id":"seg-9","actor_role":"civil_engineer","actor_id":"ENG-1","new_condition":"red","new_priority":"high","work_status":"scheduled","assigned_engineer_code":"ENG-1","scheduled_date":"2026-12-20","evidence_privacy_status":"redacted"}],"total":1,"limit":25,"offset":0}}"""
                    )
                }
                if (url.endsWith("/reports")) {
                    return HttpResponseData(
                        201,
                        """{"success":true,"data":{"report_id":"rep-1","segment_id":"seg-9","matching_status":"matched","match_distance_m":2.1,"issue_type":"pothole","duplicate_group_id":"dup-1","duplicate_of_report_id":null,"privacy_status":"redacted","faces_detected":1,"plates_detected":1,"processed_image_storage_key":"redacted_previews/rep-1.jpg","ai_status":"completed","ai_detections":[{"detection_id":"det-1","damage_type":"pothole","severity":"severe","confidence":0.88,"model_version":"yolov8s-rdd2022"}]}}"""
                    )
                }
                if (url.endsWith("/reports/rep-1")) {
                    return HttpResponseData(
                        200,
                        """{"success":true,"data":{"report_id":"rep-1","segment_id":"seg-9","latitude":18.5204,"longitude":73.8567,"location_accuracy_m":6.0,"issue_type":"pothole","description":"Deep pothole","matching_status":"matched","processing_status":"ai_processed","privacy_status":"redacted","faces_detected":1,"plates_detected":1,"processed_image_storage_key":"redacted_previews/rep-1.jpg","submitted_at":"2026-12-10T10:00:00","ai_detections":[{"detection_id":"det-1","damage_type":"pothole","severity":"severe","confidence":0.88,"model_version":"yolov8s-rdd2022"}]}}"""
                    )
                }
                if (url.endsWith("/api/engineers/logout")) {
                    return HttpResponseData(200, """{"success":true,"revoked":true}""")
                }
                return HttpResponseData(401, """{"success":false,"error":{"code":"TOKEN_EXPIRED","message":"Expired"}}""")
            }
        }
        var unauthorizedTriggered = false
        val client = SramsGisClient("http://127.0.0.1:5000", mockTransport, { currentToken }) {
            unauthorizedTriggered = true
        }
        val res = client.searchRoadSegments("NH 48", priorityFilter = "high")
        assertEquals(SearchMode.CIVILIAN_LOCATION_AWARE, res.searchMode)
        assertEquals(com.srams.gis.contracts.SearchStatus.NO_MATCHING_ROADS_IN_DB, res.searchStatus)

        val engSession = client.loginCivilEngineer("ENG-MHPN000001-001", "StrongPass1!")
        currentToken = engSession.token
        val inspRes = client.submitRoadInspection(
            "seg-9",
            RoadCondition.RED,
            workStatus = WorkStatus.SCHEDULED,
            scheduledDate = "2026-12-20",
            evidenceJpegBytes = byteArrayOf(1, 2, 3)
        )
        assertEquals("red", inspRes.getString("condition"))

        val queue = client.fetchMaintenanceQueue(WorkStatus.SCHEDULED)
        assertEquals(1, queue.total)
        assertEquals("ENG-1", queue.items.first().assignedEngineerCode)
        assertEquals("http://127.0.0.1:5000/api/v1/maintenance/act-1/evidence", client.getMaintenanceEvidenceUrl("act-1"))

        val repRes = client.submitCitizenReport(
            latitude = 18.5204,
            longitude = 73.8567,
            issueType = CitizenIssueType.POTHOLE,
            imageJpegBytes = byteArrayOf(1, 2, 3)
        )
        assertEquals("rep-1", repRes.reportId)
        assertEquals("pothole", repRes.issueType)
        assertEquals(1, repRes.facesDetected)
        assertEquals("redacted", repRes.privacyStatus)
        assertEquals("completed", repRes.aiStatus)
        assertEquals(1, repRes.aiDetections.size)
        assertEquals("pothole", repRes.aiDetections.first().damageType)

        assertFailsWith<SramsGisApiException> {
            client.submitCitizenReport(
                latitude = 18.5204,
                longitude = 73.8567,
                imageJpegBytes = ByteArray(SramsGisClient.MAX_IMAGE_UPLOAD_BYTES + 10)
            )
        }

        assertFailsWith<SramsGisApiException> {
            client.fetchNationalOverview()
        }
        assertTrue(unauthorizedTriggered)

        val fetchedReport = client.fetchCitizenReport("rep-1")
        assertEquals("rep-1", fetchedReport.reportId)
        assertEquals("matched", fetchedReport.matchingStatus)
        assertEquals("ai_processed", fetchedReport.processingStatus)
        assertEquals("redacted", fetchedReport.privacyStatus)
        assertEquals(1, fetchedReport.aiDetections.size)

        client.logoutSession(AuthRoleType.CIVIL_ENGINEER)
        assertTrue(calls.any { it.contains("/api/engineers/logout") })

        val clicks = mutableListOf<String>()
        val adapter = MapLibreSramsAdapter(
            client,
            object : SramsMapInteractionListener {
                override fun onRoadSegmentClicked(segmentId: String) {
                    clicks += "seg:$segmentId"
                }
                override fun onCorridorZoomRequested(osmWayId: Long) {
                    clicks += "way:$osmWayId"
                }
                override fun onAdminRegionClicked(regionId: String) {
                    clicks += "reg:$regionId"
                }
                override fun onTileProviderError() {}
                override fun onTileProviderLoaded() {}
            }
        )
        adapter.onFeatureTapped(mapOf("region_id" to "reg-1"))
        adapter.onFeatureTapped(mapOf("segment_id" to "seg-9"))
        assertEquals(listOf("reg:reg-1", "seg:seg-9"), clicks)

        val styleJson = JSONObject(
            adapter.buildStyleJson(
                adapter.activeTileConfig(),
                client.buildVectorTileUrlTemplate(priorityFilter = "high", cacheBuster = 2L)
            )
        )
        assertEquals(8, styleJson.getInt("version"))
        assertTrue(styleJson.getJSONObject("sources").has("srams-mvt"))
        adapter.onDestroy()
    }
}
