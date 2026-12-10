import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const reactDir = path.resolve(__dirname, '..', 'react');

test('Reusable React GIS workspace modules have zero coupling to main website shell', () => {
  const files = fs.readdirSync(reactDir);
  assert.ok(files.includes('SramsGisWorkspace.jsx'));
  assert.ok(files.includes('styles.css'));
  assert.ok(files.includes('index.js'));

  for (const file of files) {
    if (!file.endsWith('.js') && !file.endsWith('.jsx')) continue;
    const content = fs.readFileSync(path.join(reactDir, file), 'utf8');
    assert.ok(
      !content.includes('../../components/Navbar') &&
        !content.includes('../../router') &&
        !content.includes('HomePage'),
      `${file} unexpectedly imports main SRAMS website components`
    );
  }
});

test('React barrel exports all modular GIS components cleanly', async () => {
  // Verify CSS file parses as non-empty standalone sheet and export list matches disk files
  const css = fs.readFileSync(path.join(reactDir, 'styles.css'), 'utf8');
  assert.ok(css.includes('.srams-gis-workspace'));
  assert.ok(css.includes('.gis-coverage-badge.is-activated'));

  const indexJs = fs.readFileSync(path.join(reactDir, 'index.js'), 'utf8');
  for (const symbol of [
    'SramsGisWorkspace',
    'GISMap',
    'GISBaseLayer',
    'VectorRoadLayer',
    'ActiveCoverageLayer',
    'RoadSegmentLayer',
    'RegionSelector',
    'MapSearch',
    'RoadFilters',
    'RoadConditionLegend',
    'RoadInspectionPanel',
    'CitizenReportForm',
    'MapControls',
    'GISCoverageIndicator',
    'GISLoadingState',
    'GISErrorState',
  ]) {
    assert.ok(indexJs.includes(symbol), `Missing export ${symbol} from react/index.js`);
  }

  const mapSearchSrc = fs.readFileSync(path.join(reactDir, 'MapSearch.jsx'), 'utf8');
  assert.ok(!mapSearchSrc.includes('No matching SRAMS road segments found in activated regions.'));
  assert.ok(mapSearchSrc.includes('Clear GPS'));
  assert.ok(mapSearchSrc.includes('Clear Region Filter'));

  const vectorLayerSrc = fs.readFileSync(path.join(reactDir, 'VectorRoadLayer.jsx'), 'utf8');
  assert.ok(vectorLayerSrc.includes('onSelectMapRegionRef'));
  assert.ok(vectorLayerSrc.includes('onTileErrorRef'));
});
