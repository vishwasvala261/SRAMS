package com.srams.app.citizen.location

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import com.google.android.gms.tasks.Task
import com.srams.app.citizen.util.AppResult
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume

data class DeviceLocation(
    val latitude: Double,
    val longitude: Double,
    val accuracyM: Float
)

/**
 * Wrapper around FusedLocationProviderClient.
 * Never logs coordinates (AGENTS.md Section 10).
 */
class DeviceLocationProvider(appContext: Context) {

    private val client: FusedLocationProviderClient =
        LocationServices.getFusedLocationProviderClient(appContext)

    @SuppressLint("MissingPermission")
    suspend fun fetchCurrentLocation(): AppResult<DeviceLocation> {
        val tokenSource = CancellationTokenSource()
        val current = awaitLocationTask(
            client.getCurrentLocation(Priority.PRIORITY_HIGH_ACCURACY, tokenSource.token),
            onCancel = { tokenSource.cancel() }
        )
        val resolved = current ?: awaitLocationTask(client.lastLocation)
        return if (resolved != null) {
            AppResult.Success(
                DeviceLocation(
                    latitude = resolved.latitude,
                    longitude = resolved.longitude,
                    accuracyM = resolved.accuracy
                )
            )
        } else {
            AppResult.Error("Unable to get GPS location right now. You can place the pin manually.")
        }
    }

    private suspend fun awaitLocationTask(
        task: Task<Location>,
        onCancel: (() -> Unit)? = null
    ): Location? = suspendCancellableCoroutine { cont ->
        cont.invokeOnCancellation { onCancel?.invoke() }
        task.addOnSuccessListener { location ->
            if (cont.isActive) cont.resume(location)
        }.addOnFailureListener {
            if (cont.isActive) cont.resume(null)
        }
    }
}
