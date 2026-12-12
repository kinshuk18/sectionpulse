# SectionPulse web

Angular 22 + Leaflet. Needs Node 24.15 or later.

Data is scraped third-party public data, not official CRIS/NTES/RTIS data.

Start the model service (port 8000) and the API (port 8080) first, then:

    npm install
    npm start          # http://localhost:4200, /api is proxied to 8080
    npm test -- --watch=false
    npm run build

Sign in as `viewer` or `controller` with the passwords from the repo's `.env`.
Only the controller sees "Refresh ranking data".

Map tiles come from OpenStreetMap. Lines join stations directly and are not track geometry.
