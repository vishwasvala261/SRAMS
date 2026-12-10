package com.srams.app.engineer.data.api

import com.srams.app.engineer.data.mock.InspectionFormState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import retrofit2.HttpException
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import java.io.File

interface EngineerInspectionFormApi {
    @GET("api/engineer/inspections/assignments/{assignmentId}")
    suspend fun getAssignment(@Path("assignmentId") assignmentId: String): EngineerAssignmentDetailResponse

    @GET("api/engineer/inspections/{inspectionId}")
    suspend fun getInspection(@Path("inspectionId") inspectionId: String): InspectionDetailApiResponse

    @POST("api/engineer/inspections/draft")
    suspend fun saveDraft(@Body request: InspectionDraftRequest): InspectionDetailApiResponse

    @Multipart
    @POST("api/engineer/inspections/{inspectionId}/photos")
    suspend fun uploadPhoto(
        @Path("inspectionId") inspectionId: String,
        @Part photograph: MultipartBody.Part
    ): InspectionDetailApiResponse

    @POST("api/engineer/inspections/{inspectionId}/submit")
    suspend fun submitInspection(
        @Path("inspectionId") inspectionId: String,
        @Body request: InspectionDraftRequest
    ): InspectionDetailApiResponse
}

sealed interface AssignmentPrefillResult {
    data class Success(val assignment: EngineerAssignmentDto) : AssignmentPrefillResult
    data object Unauthorized : AssignmentPrefillResult
    data class Failure(val message: String) : AssignmentPrefillResult
}

sealed interface InspectionDetailResult {
    data class Success(val inspection: InspectionDetailRecordDto) : InspectionDetailResult
    data object Unauthorized : InspectionDetailResult
    data class Failure(
        val message: String,
        val fields: Map<String, String> = emptyMap()
    ) : InspectionDetailResult
}

object EngineerInspectionFormClient {
    private val json = Json { ignoreUnknownKeys = true }
    private val api = EngineerAuthClient.createService(EngineerInspectionFormApi::class.java)

    suspend fun getAssignment(assignmentId: String): AssignmentPrefillResult = withContext(Dispatchers.IO) {
        try {
            val res = api.getAssignment(assignmentId)
            val assignment = res.assignment
            if (res.success && assignment != null) {
                AssignmentPrefillResult.Success(assignment)
            } else {
                AssignmentPrefillResult.Failure("Unable to load assignment details right now.")
            }
        } catch (e: HttpException) {
            if (e.code() == 401) {
                EngineerSessionStore.clear()
                AssignmentPrefillResult.Unauthorized
            } else {
                val (msg, _) = parseHttpError(e, "Unable to load assignment details right now.")
                AssignmentPrefillResult.Failure(msg)
            }
        } catch (_: Exception) {
            AssignmentPrefillResult.Failure("Unable to load assignment details right now.")
        }
    }

    suspend fun getInspection(inspectionId: String): InspectionDetailResult =
        executeDetailCall("Unable to load inspection details right now.") {
            api.getInspection(inspectionId)
        }

    suspend fun saveDraft(state: InspectionFormState): InspectionDetailResult =
        executeDetailCall("Unable to save the draft right now. Please try again.") {
            api.saveDraft(state.toDraftRequest())
        }

    suspend fun uploadSinglePhoto(inspectionId: String, localPath: String): InspectionDetailResult {
        val file = File(localPath)
        if (!file.exists()) {
            return InspectionDetailResult.Failure("Selected photograph file could not be read.")
        }
        val mime = when (file.extension.lowercase()) {
            "png" -> "image/png"
            "webp" -> "image/webp"
            else -> "image/jpeg"
        }
        val part = MultipartBody.Part.createFormData(
            "photographs",
            file.name,
            file.asRequestBody(mime.toMediaType())
        )
        return executeDetailCall("Unable to upload photograph right now. Please try again.") {
            api.uploadPhoto(inspectionId, part)
        }
    }

    suspend fun submitInspection(inspectionId: String, state: InspectionFormState): InspectionDetailResult =
        executeDetailCall("Unable to submit the inspection right now. Please try again.") {
            api.submitInspection(inspectionId, state.toDraftRequest())
        }

    private suspend fun executeDetailCall(
        fallbackMessage: String,
        call: suspend () -> InspectionDetailApiResponse
    ): InspectionDetailResult = withContext(Dispatchers.IO) {
        try {
            val res = call()
            val record = res.inspection
            if (res.success && record != null && record.inspectionId.isNotBlank()) {
                InspectionDetailResult.Success(record)
            } else {
                InspectionDetailResult.Failure(fallbackMessage)
            }
        } catch (e: HttpException) {
            if (e.code() == 401) {
                EngineerSessionStore.clear()
                InspectionDetailResult.Unauthorized
            } else {
                val (msg, fields) = parseHttpError(e, fallbackMessage)
                InspectionDetailResult.Failure(msg, fields)
            }
        } catch (_: Exception) {
            InspectionDetailResult.Failure(fallbackMessage)
        }
    }

    private fun parseHttpError(e: HttpException, fallback: String): Pair<String, Map<String, String>> {
        val raw = e.response()?.errorBody()?.string().orEmpty()
        val parsed = runCatching { json.decodeFromString<EngineerApiErrorResponse>(raw) }.getOrNull()
        val fields = parsed?.error?.fields.orEmpty()
        val msg = parsed?.error?.message?.takeIf { it.isNotBlank() } ?: fallback
        return msg to fields
    }
}
