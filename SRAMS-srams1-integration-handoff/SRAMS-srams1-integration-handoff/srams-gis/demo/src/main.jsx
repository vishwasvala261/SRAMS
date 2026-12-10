import React from 'react';
import { createRoot } from 'react-dom/client';
import '../../react/styles.css';
import './demo.css';
import DemoApp from './DemoApp.jsx';

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <DemoApp />
  </React.StrictMode>
);
