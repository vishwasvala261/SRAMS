package com.srams.app.engineer.data.api

import com.srams.app.engineer.data.mock.InspectionAssignment
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import retrofit2.HttpException
import retrofit2.http.GET

@Serializable
data class EngineerAssignmentDto(
    @SerialName("assignment_id") val assignmentId: String = "",
    @SerialName("road_id") val roadId: String = "",
    @SerialName("road_name") val roadName: String = "",
    val location: String = "",
    @SerialName("deadline_display") val deadlineDisplay: String = "",
    @SerialName("deadline_input") val deadlineInput: String = "",
    val status: String = "",
    @SerialName("deadline_status") val deadlineStatus: String = "",
    @SerialName("active_draft_id") val activeDraftId: String? = null,
    @SerialName("started_at") val startedAt: String? = null,
    @SerialName("completed_report_id") val completedReportId: String? = null,
    @SerialName("assigned_engineer_id") val assignedEngineerId: String = ""
)

@Serializable
data class EngineerAssignmentsResponse(
    val success: Boolean = false,
    val assignments: List<EngineerAssignmentDto> = emptyList()
)

interface EngineerInspectionsApi {
    @GET("api/engineer/inspections/assignments")
    suspend fun listAssignments(): EngineerAssignmentsResponse
}

sealed interface EngineerAssignmentsResult {
    data class Success(val assignments: List<InspectionAssignment>) : EngineerAssignmentsResult
    data object Unauthorized : EngineerAssignmentsResult
    data class Failure(val message: String) : EngineerAssignmentsResult
}

object EngineerInspectionsClient {
    private val api = EngineerAuthClient.createService(EngineerInspectionsApi::class.java)

    suspend fun listAssignments(): EngineerAssignmentsResult = withContext(Dispatchers.IO) {
        try {
            val res = api.listAssignments()
            if (!res.success) {
                return@withContext EngineerAssignmentsResult.Failure("Unable to load your inspections right now.")
            }
            val mapped = res.assignments.map {
                InspectionAssignment(
                    assignmentId = it.assignmentId,
                    roadId = it.roadId,
                    roadName = it.roadName,
                    location = it.location,
                    deadlineDisplay = it.deadlineDisplay,
                    deadlineInput = it.deadlineInput,
                    status = it.status,
                    deadlineStatus = it.deadlineStatus,
                    activeDraftId = it.activeDraftId,
                    startedAt = it.startedAt,
                    completedReportId = it.completedReportId,
                    assignedEngineerId = it.assignedEngineerId
                )
            }
            EngineerAssignmentsResult.Success(mapped)
        } catch (e: HttpException) {
            if (e.code() == 401) {
                EngineerSessionStore.clear()
                EngineerAssignmentsResult.Unauthorized
            } else {
                EngineerAssignmentsResult.Failure("Unable to load your inspections right now.")
            }
        } catch (_: Exception) {
            EngineerAssignmentsResult.Failure("Unable to load your inspections right now.")
        }
    }
}
