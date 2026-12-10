package com.srams.android

import android.Manifest
import android.annotation.SuppressLint
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.srams.android.databinding.ActivityMainBinding
import com.srams.gis.android.MapLibreSramsAdapter
import com.srams.gis.android.SramsMapInteractionListener
import com.srams.gis.core.GpsLocationReading
import com.srams.gis.core.SramsGisDefaults
import com.srams.gis.core.SramsLocationBridge
import com.srams.gis.sdk.SramsGisClient
import org.maplibre.android.MapLibre
import org.maplibre.android.camera.CameraPosition
import org.maplibre.android.camera.CameraUpdateFactory
import org.maplibre.android.geometry.LatLng
import org.maplibre.android.geometry.LatLngBounds
import org.maplibre.android.maps.MapLibreMap
import org.maplibre.android.maps.Style
import java.util.concurrent.Executors

/**
 * Native Android Entry Activity rendering pan-India SRAMS GIS via MapLibre GL Native
 * and the shared `SramsGisClient` + `MapLibreSramsAdapter` Kotlin SDK foundation.
 */
class MainActivity : AppCompatActivity(), SramsMapInteractionListener {

    private lateinit var binding: ActivityMainBinding
    private lateinit var fusedLocationClient: FusedLocationProviderClient
    private val ioExecutor = Executors.newSingleThreadExecutor()

    private val gisClient: SramsGisClient by lazy {
        SramsGisClient(BuildConfig.SRAMS_API_BASE_URL)
    }
    private lateinit var mapAdapter: MapLibreSramsAdapter
    private var mapLibreMap: MapLibreMap? = null
    private var latestReading: GpsLocationReading? = null

    private val locationPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { grants ->
        val fine = grants[Manifest.permission.ACCESS_FINE_LOCATION] == true
        val coarse = grants[Manifest.permission.ACCESS_COARSE_LOCATION] == true
        if (fine || coarse) {
            fetchCurrentLocation(centerMap = true)
        } else {
            binding.selectionStatusText.text =
                "GPS permission denied; using national map browsing without auto-centering."
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        MapLibre.getInstance(this)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        fusedLocationClient = LocationServices.getFusedLocationProviderClient(this)
        mapAdapter = MapLibreSramsAdapter(gisClient, this).apply {
            configureTileProvider(
                provider = BuildConfig.SRAMS_TILE_PROVIDER,
                mapTilerApiKey = BuildConfig.SRAMS_MAPTILER_API_KEY
            )
        }

        binding.mapView.onCreate(savedInstanceState)
        binding.mapView.getMapAsync { map ->
            mapLibreMap = map
            map.cameraPosition = CameraPosition.Builder()
                .target(LatLng(SramsGisDefaults.INDIA_CENTER.lat, SramsGisDefaults.INDIA_CENTER.lon))
                .zoom(SramsGisDefaults.INDIA_INITIAL_ZOOM)
                .build()
            applyAdapterStyle(map)

            map.addOnMapClickListener { latLng ->
                val screenPt = map.projection.toScreenLocation(latLng)
                val features = map.queryRenderedFeatures(
                    screenPt,
                    "srams-roads-outline",
                    "srams-admin-fill"
                )
                features.firstOrNull()?.let { feature ->
                    val props = mutableMapOf<String, Any?>()
                    feature.properties()?.entrySet()?.forEach { (k, v) ->
                        props[k] = when {
                            v.isJsonNull -> null
                            v.isJsonPrimitive && v.asJsonPrimitive.isNumber -> v.asLong
                            v.isJsonPrimitive && v.asJsonPrimitive.isBoolean -> v.asBoolean
                            else -> v.asString
                        }
                    }
                    mapAdapter.onFeatureTapped(props)
                }
                true
            }
        }

        binding.mapView.addOnDidFailLoadingMapListener {
            onTileProviderError()
        }

        binding.gpsFocusButton.setOnClickListener { ensureLocationAndCenter() }
        binding.searchButton.setOnClickListener { runRoadSearch() }
        binding.reportRoadIssueButton.setOnClickListener {
            val intent = Intent(this, CitizenReportActivity::class.java).apply {
                latestReading?.let { reading ->
                    putExtra(CitizenReportActivity.EXTRA_LAT, reading.latitude)
                    putExtra(CitizenReportActivity.EXTRA_LON, reading.longitude)
                    reading.accuracyMeters?.let { acc ->
                        putExtra(CitizenReportActivity.EXTRA_ACC, acc)
                    }
                    reading.bearingDegrees?.let { brg ->
                        putExtra(CitizenReportActivity.EXTRA_BEARING, brg)
                    }
                }
            }
            startActivity(intent)
        }

        loadCoverageBanner()
    }

    private fun applyAdapterStyle(map: MapLibreMap) {
        val styleJson = mapAdapter.buildStyleJson(
            tileConfig = mapAdapter.activeTileConfig(),
            vectorTileUrlTemplate = gisClient.buildVectorTileUrlTemplate(),
            showBoundaries = true
        )
        map.setStyle(Style.Builder().fromJson(styleJson)) {
            mapAdapter.handleTileLoaded()
        }
    }

    private fun loadCoverageBanner() {
        ioExecutor.execute {
            runCatching {
                val overview = gisClient.fetchNationalOverview()
                val text = "India: ${overview.hierarchy.states} States + ${overview.hierarchy.unionTerritories} UTs | Active SRAMS Regions: ${overview.activeRegions.size} (${overview.roads.totalImportedSegments} road segs) | Awaiting: ${overview.coverage.awaitingActivationMunicipalitiesCount}"
                runOnUiThread { binding.coverageBannerText.text = text }
            }.onFailure { err ->
                runOnUiThread {
                    binding.coverageBannerText.text =
                        "Network unavailable (${err.message ?: "offline"}). Reconnecting cleanly..."
                }
            }
        }
    }

    private fun runRoadSearch() {
        val q = binding.searchQueryInput.text.toString().trim()
        if (q.isEmpty()) return
        binding.selectionStatusText.text = "Searching corridors for \"$q\"..."
        ioExecutor.execute {
            runCatching {
                val resp = gisClient.searchRoadSegments(
                    query = q,
                    userLat = latestReading?.latitude,
                    userLon = latestReading?.longitude,
                    limit = 5
                )
                val first = resp.items.firstOrNull()
                runOnUiThread {
                    if (first == null) {
                        binding.selectionStatusText.text = "No matching SRAMS road records for \"$q\"."
                    } else {
                        binding.selectionStatusText.text =
                            "${first.displayTitle} · ${first.condition.wireValue.uppercase()} · ${first.municipalityName ?: "Unassigned"} (${first.segmentCount} segs)"
                        val bounds = LatLngBounds.Builder()
                            .include(LatLng(first.bbox.minLat, first.bbox.minLon))
                            .include(LatLng(first.bbox.maxLat, first.bbox.maxLon))
                            .build()
                        mapLibreMap?.animateCamera(CameraUpdateFactory.newLatLngBounds(bounds, 64))
                    }
                }
            }.onFailure { err ->
                runOnUiThread {
                    binding.selectionStatusText.text = "Search failed: ${err.message}"
                }
            }
        }
    }

    private fun ensureLocationAndCenter() {
        val fineOk = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        val coarseOk = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        if (fineOk || coarseOk) {
            fetchCurrentLocation(centerMap = true)
        } else {
            locationPermLauncher.launch(
                arrayOf(
                    Manifest.permission.ACCESS_FINE_LOCATION,
                    Manifest.permission.ACCESS_COARSE_LOCATION
                )
            )
        }
    }

    @SuppressLint("MissingPermission")
    private fun fetchCurrentLocation(centerMap: Boolean) {
        fusedLocationClient.getCurrentLocation(Priority.PRIORITY_HIGH_ACCURACY, null)
            .addOnSuccessListener { loc ->
                if (loc == null) {
                    binding.selectionStatusText.text = "GPS fix temporarily unavailable."
                    return@addOnSuccessListener
                }
                val reading = GpsLocationReading(
                    latitude = loc.latitude,
                    longitude = loc.longitude,
                    accuracyMeters = if (loc.hasAccuracy()) loc.accuracy.toDouble() else null,
                    bearingDegrees = if (loc.hasBearing()) loc.bearing.toDouble() else null
                )
                latestReading = reading
                val usable = SramsLocationBridge.isUsableForRoadMatch(reading)
                binding.selectionStatusText.text =
                    "GPS: ${"%.5f".format(reading.latitude)}, ${"%.5f".format(reading.longitude)} (±${reading.accuracyMeters?.toInt() ?: 0} m) · ${if (usable) "Ready to report" else "Low accuracy"}"
                if (centerMap) {
                    mapLibreMap?.animateCamera(
                        CameraUpdateFactory.newLatLngZoom(LatLng(reading.latitude, reading.longitude), 15.0)
                    )
                }
            }
            .addOnFailureListener {
                binding.selectionStatusText.text = "Unable to obtain GPS fix."
            }
    }

    override fun onRoadSegmentClicked(segmentId: String) {
        ioExecutor.execute {
            runCatching {
                val detail = gisClient.fetchRoadSegmentDetail(segmentId)
                val p = detail.segmentProperties
                runOnUiThread {
                    binding.selectionStatusText.text =
                        "${p.roadName ?: p.roadRef ?: p.highway} · ${p.condition.wireValue.uppercase()} · Priority: ${p.maintenancePriority.wireValue} · ${p.municipalityName ?: "Unassigned"}"
                }
            }.onFailure { err ->
                runOnUiThread { binding.selectionStatusText.text = "Error loading segment: ${err.message}" }
            }
        }
    }

    override fun onCorridorZoomRequested(osmWayId: Long) {
        binding.selectionStatusText.text = "Selected OSM corridor way $osmWayId"
    }

    override fun onAdminRegionClicked(regionId: String) {
        ioExecutor.execute {
            runCatching {
                val region = gisClient.fetchRegionDetail(regionId, includeGeometry = false)
                runOnUiThread {
                    binding.selectionStatusText.text =
                        if (region.hasActiveRoads) {
                            "${region.name} (${region.activeSegmentCount} active SRAMS segments)"
                        } else {
                            "${region.name}: Boundary mapped, SRAMS road intelligence not yet activated."
                        }
                }
            }
        }
    }

    override fun onTileProviderError() {
        val next = mapAdapter.handleTileError()
        val currentMap = mapLibreMap ?: return
        applyAdapterStyle(currentMap)
        binding.selectionStatusText.text = "Basemap provider switched to ${next.providerLabel}."
    }

    override fun onTileProviderLoaded() {}

    override fun onStart() {
        super.onStart()
        binding.mapView.onStart()
    }

    override fun onResume() {
        super.onResume()
        binding.mapView.onResume()
    }

    override fun onPause() {
        super.onPause()
        binding.mapView.onPause()
    }

    override fun onStop() {
        super.onStop()
        binding.mapView.onStop()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        binding.mapView.onSaveInstanceState(outState)
    }

    override fun onLowMemory() {
        super.onLowMemory()
        binding.mapView.onLowMemory()
    }

    override fun onDestroy() {
        super.onDestroy()
        binding.mapView.onDestroy()
        mapAdapter.onDestroy()
        ioExecutor.shutdownNow()
    }
}
