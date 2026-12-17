const fs = require('fs');
const value = process.env.JOB_SCOUT_API_URL || '';
if (value && !/^https:\/\/[a-zA-Z0-9.-]+(?::\d+)?$/.test(value)) throw new Error('JOB_SCOUT_API_URL must be an HTTPS origin without a trailing slash');
fs.writeFileSync('frontend/config.js', 'window.JOB_SCOUT_API = ' + JSON.stringify(value) + ';\n');
