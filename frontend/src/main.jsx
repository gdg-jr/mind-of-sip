// Entry point of the React page: apply the saved brightness before the first paint (no flash of the wrong colours), then draw <App/>.
import React from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';
import App from './App.jsx';
import { applyLevel, savedLevel } from './theme.js';

applyLevel(savedLevel());
createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>);
