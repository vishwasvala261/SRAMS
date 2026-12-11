# Third-Party Notices

This file records known third-party software and data sources included or referenced by SRAMS. It is not a license for the SRAMS project itself. No project-wide LICENSE was added because the project owner has not selected one.

## OSM-derived road pilot data

The southern Pune candidate inventory and its related preview artifacts identify OpenStreetMap Overpass API as the road source. Preserve this attribution:

Copyright OpenStreetMap contributors. Road data is available under the Open Database License (ODbL). Source and license information: https://www.openstreetmap.org/copyright

SRAMS setup does not contact OSM/Overpass or import road data. Provider use and bulk ingestion require separate configuration and operator action.

## Pune municipal boundary

The included Pune PMC boundary identifies answerquest/pune-2022-wards and the PMC Final Prabhag Rachna 2022 as its source. The upstream repository README declares the digitized dataset under the MIT License and includes a LICENSE file: https://github.com/answerquest/pune-2022-wards

The local GeoJSON metadata also contains the text “MIT / CC-BY-SA-2.5 India.” Preserve the source attribution and consult the upstream notices and source PMC maps before reusing or redistributing derived boundary data.

## Local Government Directory index

The local index identifies the Local Government Directory, Ministry of Panchayati Raj, and the planemad/india-local-government-directory source. Its metadata declares the Government Open Data License - India (GODL). The license requires attribution to provider, source, and license: https://data.gov.in/Godl

Source data catalogue: https://data.gov.in/catalog/local-government-directory-lgd

## Ultralytics and RDD2022

The backend dependency list includes Ultralytics and Torch. Ultralytics states that its YOLO software/models are available under AGPL-3.0, with an enterprise license for use cases that cannot meet AGPL obligations: https://www.ultralytics.com/license

The SRAMS model weights and RDD showcase image are intentionally not included in this release. The model card declares AGPL-3.0: https://huggingface.co/dronefreak/rdd2022-yolov8s

RDD2022 image terms are not bundled here. Available sources report different terms: the NLM catalogue lists the Figshare record as CC BY 4.0, while an unofficial Hugging Face dataset re-export describes CC BY-SA 4.0. The sample image is excluded pending provenance and redistribution confirmation:

- https://datasetcatalog.nlm.nih.gov/dataset?q=0002744249
- https://huggingface.co/datasets/ilyes2027/RDD2022

If a user supplies a model, they are responsible for confirming its provenance, license, attribution, and compatibility with their intended use. SRAMS does not download a model automatically.

## Java, Gradle, Python, and JavaScript dependencies

Runtime and development dependencies are declared in backend/requirements.txt, package.json, package-lock.json, and the Gradle build files. Their respective upstream licenses remain applicable. A generated Gradle wrapper uses Gradle under its Apache License 2.0; see https://github.com/gradle/gradle/blob/master/LICENSE.

The SRAMS project itself has no selected license in this release.

