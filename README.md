# Vohls Stream Lab

The application is hosted privately. The Pages entry point redirects to sign-in.

The scheduled refresh saves only an encrypted snapshot on the data branch. The private reader key lives in the site's secret settings. The job resumes prediction history using a separate recovery key derived from ESPN_S2. Before rotating that secret, preserve the latest snapshot through the authenticated app and arrange migration to the new key.

Local tests require a private data.json fixture downloaded from the authenticated app. Keep league data out of Git and workflow logs.
