# Healthcare AI Agent — Clinical API Portal

A modern, role-based UI for interacting with the Healthcare AI Agent API. Built with Tailwind CSS (CDN), vanilla JavaScript, and designed with Epic-style visual language for healthcare applications.

## ✨ Features

- **Modern dark theme** with Epic-style clinical visual language
- **Role-based navigation** for clinicians, administrators, patients, and researchers
- **Progressive disclosure** with clean, accessible UI components
- **Status chips** for abnormal results (normal, warning, critical, pending)
- **Copyable JSON responses** with syntax highlighting
- **Searchable endpoint list** from OpenAPI spec
- **Request builder** with headers, body, and token management
- **Role-based templates** for quick testing
- **Responsive layout** with glass-morphism panels and dark mode support
- **Accessibility compliant** (WCAG AA) with proper focus states and ARIA labels
- **Dark mode** with smooth transition

## 📂 File Structure

```
frontend/ui/
├── index.html      # Main page (sidebar + request builder + response panel)
├── tailwind.css    # Optional Tailwind overrides
├── README.md       # This file
└── assets/
    └── logo.png    # Optional product logo (add your logo here)
```

## 🚀 Getting Started

1. **Prerequisites**:
   - A running Healthcare AI Agent API server on `http://127.0.0.1:8001`
   - Modern browser (Chrome, Firefox, Edge, or Safari)

2. **Development**:
   ```bash
   cd /sessions/gallant-peaceful-noetherd96a76/mnt/healthcare-ai-agent/frontend/ui
   # Open index.html in your browser
   # No build tools or npm required - just open the file
   ```

3. **Deploy to AWS (S3 + CloudFront)**:
   1. Create an S3 bucket (e.g., `my-healthcare-ui`)
   2. Enable "Static website hosting" with `index.html` as the index document
   3. Upload the contents of `frontend/ui/` to the bucket root
   4. (Optional) Create a CloudFront distribution for HTTPS and edge caching
   5. Point your domain (e.g., `api.myhealthcare.com`) to the CloudFront distribution

## 🎨 Design Principles

- **Color palette**: Soft slate background with brand teal accents (Epic-style)
- **Typography**: Inter for body, JetBrains Mono for code/results
- **Components**: Glass panels with backdrop blur, status chips, progressive disclosure
- **Accessibility**: WCAG AA compliance, keyboard navigation, screen reader friendly
- **Dark mode**: Seamless transition with system preference detection

## 🧪 Usage

1. **Load endpoints**: The sidebar automatically populates with API endpoints from your backend's OpenAPI spec (`/docs/json`)
2. **Select an endpoint**: Click any item in the sidebar to auto-fill the method and URL
3. **Build requests**:
   - Select HTTP method (GET, POST, PUT, etc.)
   - Enter endpoint path
   - Add headers (including Authorization Bearer token)
   - Enter request body (JSON or plain text)
3. **Send request**: Click the blue "Send Request" button
4. **View response**: See status, headers, and formatted JSON response
5. **Copy response**: Click the copy button to copy the response to clipboard

## 🌓 Dark Mode

The UI automatically detects system theme preference. You can toggle dark/light mode using the sun/moon icon in the top navigation bar.

## 🔐 Authentication

- The UI stores JWT tokens in `localStorage` under key `hcai_token`
- Sign in using `/auth/login` endpoint and copy the token from the response
- The UI will automatically attach the token to all requests with `Authorization: Bearer <token>`

## 📱 Responsive Design

The UI is fully responsive and works on desktop, tablet, and mobile devices. The sidebar collapses on smaller screens, and the main content adapts to the viewport.

## 📦 Deployment to AWS

1. Create an S3 bucket (e.g., `my-healthcare-ui`)
2. Enable "Static website hosting" and set `index.html` as the index document
3. Upload the contents of `frontend/ui/` to the bucket
4. (Recommended) Create a CloudFront distribution for HTTPS and global CDN
5. Update DNS to point to the CloudFront distribution

The UI will be available at the S3 endpoint or CloudFront domain.

---

**Note**: This UI is designed to work with the Healthcare AI Agent API running on `http://127.0.0.1:8001`. Adjust the `API_ROOT` constant in `app.js` if your API is hosted elsewhere.

---

**Created with** ❤️ **by the Healthcare AI Agent team**  
Built with Tailwind CSS (CDN), vanilla JavaScript, and Epic-style design principles.