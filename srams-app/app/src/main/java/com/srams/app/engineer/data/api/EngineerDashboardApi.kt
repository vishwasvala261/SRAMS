package com.srams.app.engineer.data.api

import com.srams.app.engineer.data.mock.EngineerNotification
import com.srams.app.engineer.data.mock.InspectionSummary
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import retrofit2.HttpException
import retrofit2.http.GET

@Serializable
data class EngineerInspectionDto(
    @SerialName("inspection_id") val inspectionId: String = "",
    @SerialName("assignment_id") val assignmentId: String? = null,
    @SerialName("road_id") val roadId: String = "",
    @SerialName("road_name") val roadName: String = "",
    @SerialName("road_location") val roadLocation: String = "",
    val status: String = "",
    @SerialName("inspection_date") val inspectionDate: String = "",
    @SerialName("inspection_time") val inspectionTime: String = "",
    @SerialName("photo_count") val photoCount: Int = 0,
    @SerialName("recommended_priority") val recommendedPriority: String? = null
)

@Serializable
data class EngineerInspectionsListResponse(
    val success: Boolean = false,
    val inspections: List<EngineerInspectionDto> = emptyList()
)

@Serializable
data class EngineerNotificationDto(
    @SerialName("notification_id") val notificationId: String = "",
    val title: String = "",
    val message: String = "",
    val timestamp: String = "",
    val unread: Boolean = false,
    @SerialName("action_url") val actionUrl: String? = null
)

@Serializable
data class EngineerNotificationsResponse(
    val success: Boolean = false,
    val notifications: List<EngineerNotificationDto> = emptyList(),
    @SerialName("unread_count") val unreadCount: Int = 0
)

interface EngineerDashboardApi {
    @GET("api/engineer/inspections")
    suspend fun listInspections(): EngineerInspectionsListResponse

    @GET("api/engineer/notifications")
    suspend fun listNotifications(): EngineerNotificationsResponse
}

sealed interface ApiListResult<out T> {
    data class Success<T>(val items: List<T>) : ApiListResult<T>
    data object Unauthorized : ApiListResult<Nothing>
    data class Failure(val message: String) : ApiListResult<Nothing>
}

object EngineerDashboardClient {
    private val api = EngineerAuthClient.createService(EngineerDashboardApi::class.java)

    suspend fun listInspections(): ApiListResult<InspectionSummary> = withContext(Dispatchers.IO) {
        try {
            val res = api.listInspections()
            if (!res.success) return@withContext ApiListResult.Failure("Unable to load inspections.")
            ApiListResult.Success(res.inspections.map {
                InspectionSummary(
                    inspectionId = it.inspectionId,
                    assignmentId = it.assignmentId,
                    roadId = it.roadId,
                    roadName = it.roadName,
                    roadLocation = it.roadLocation,
                    status = it.status,
                    inspectionDate = it.inspectionDate,
                    inspectionTime = it.inspectionTime,
                    photoCount = it.photoCount,
                    recommendedPriority = it.recommendedPriority
                )
            })
        } catch (e: HttpException) {
            if (e.code() == 401) {
                EngineerSessionStore.clear()
                ApiListResult.Unauthorized
            } else ApiListResult.Failure("Unable to load inspections.")
        } catch (_: Exception) {
            ApiListResult.Failure("Unable to load inspections.")
        }
    }

    suspend fun listNotifications(): ApiListResult<EngineerNotification> = withContext(Dispatchers.IO) {
        try {
            val res = api.listNotifications()
            if (!res.success) return@withContext ApiListResult.Failure("Unable to load notifications.")
            ApiListResult.Success(res.notifications.map {
                EngineerNotification(
                    notificationId = it.notificationId,
                    title = it.title,
                    message = it.message,
                    timestamp = it.timestamp,
                    unread = it.unread,
                    actionUrl = it.actionUrl
                )
            })
        } catch (e: HttpException) {
            if (e.code() == 401) {
                EngineerSessionStore.clear()
                ApiListResult.Unauthorized
            } else ApiListResult.Failure("Unable to load notifications.")
        } catch (_: Exception) {
            ApiListResult.Failure("Unable to load notifications.")
        }
    }
}
