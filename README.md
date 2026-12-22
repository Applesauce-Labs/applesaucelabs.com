# Applesauce Labs Website

Welcome to the Applesauce Labs website repository! This site is built using [Docusaurus 3](https://docusaurus.io/) and is hosted on GitHub Pages. This README provides instructions for setting up the development environment, testing changes, and deploying updates to the live site.

## Development

Use Node.js 24 and npm. Install locked dependencies with `npm ci`.
The Sugarhouse test command is `npm ci && npm run build && npm run typecheck`.
CI also runs `node --test scripts/check-deploy.test.mjs` and
`python3 -B scripts/test_publish.py` with Python 3.11 and Git.

## Testing Changes

### 1. Run the Development Server

Start the development server to test your changes locally.

```bash
npm run start
```

- **Access the Site Locally**

  Open your browser and navigate to `http://localhost:3000`.

- **Hot Reloading**

  The development server supports hot reloading. Any changes you make to the source files will automatically refresh the page.

### 2. Build the Site Locally

To test the production build locally:

```bash
npm run build
```

This command generates the static files in the `build` directory.

### 3. Serve the Built Site Locally

```bash
npm run serve
```

- **Access the Site**

  Open your browser and navigate to `http://localhost:3000`.

- **Purpose**

  This allows you to test the production version of the site locally before deploying.

## Deployment

Merge work into `rc`. Reserve `main` for approved releases. Choose **Release and deploy**
in Sugarhouse. The bundled `sugar release` updates the version in `package.json`,
tags the merge commit as `vX.Y.Z` and carries the version back to `rc`.

The read-only tag workflow builds the site once, including `CNAME`, `.nojekyll`
and the full release commit in `version.txt`. Sugarhouse runs `scripts/publish.py`
with its existing GitHub App on the board. It verifies the workflow run, archive
digest, contents and current release before appending the site to `gh-pages`.
No personal token or Actions publishing secret is needed. The legacy
`npm run deploy` bypasses these checks. Keep routine publishing in Sugarhouse.

The deploy step checks https://applesaucelabs.com/version.txt against
`SUGARHOUSE_RELEASE_SHA`. Exit 75 schedules another check every 15 minutes
for up to 24 hours. If the marker stays stale, inspect the Pages build and
domain before retrying. For an expired artifact, rerun the tag workflow
before retrying publication. To roll back content, revert on `rc` and
authorize a new release.
