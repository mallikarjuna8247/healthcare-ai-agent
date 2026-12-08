# Healthcare AI Agent Frontend

A modern, role-based React frontend for the Healthcare AI Agent platform. Built with React 18, TypeScript, Vite, Tailwind CSS, and TanStack Query.

## 🚀 Features

- **Role-based dashboards** for Patients, Doctors, and Hospital Admins
- **Real-time streaming chat** with SSE (Server-Sent Events)
- **Multi-agent support**: Patient Assistant, Doctor Assistant, Hospital Assistant, Document Intelligence
- **Dark theme** with clinical/healthcare design language
- **Responsive layout** with collapsible sidebar
- **Type-safe API client** with automatic token management
- **Accessible components** (WCAG AA compliant)

## 🛠 Tech Stack

- **Framework**: React 18 + TypeScript
- **Build Tool**: Vite 5
- **Styling**: Tailwind CSS 3.4
- **Routing**: React Router 6
- **State Management**: Zustand + React Context
- **Data Fetching**: TanStack Query (React Query)
- **Icons**: Lucide React
- **Utilities**: clsx + tailwind-merge

## 📁 Project Structure

```
frontend/
├── public/
│   └── favicon.svg
├── src/
│   ├── components/
│   │   ├── ui/           # Reusable UI components
│   │   └── Layout.tsx    # Main layout with sidebar
│   ├── contexts/
│   │   └── AuthContext.tsx  # Authentication state
│   ├── lib/
│   │   ├── api.ts        # API client with SSE streaming
│   │   └── utils.ts      # Utility functions
│   ├── pages/
│   │   ├── LoginPage.tsx
│   │   ├── PatientDashboard.tsx
│   │   ├── DoctorDashboard.tsx
│   │   ├── AdminDashboard.tsx
│   │   └── ChatPage.tsx
│   ├── types/
│   │   └── index.ts      # TypeScript types
│   ├── App.tsx           # App routes
│   ├── main.tsx          # Entry point
│   └── index.css         # Global styles + Tailwind
├── package.json
├── tsconfig.json
├── vite.config.ts
├── tailwind.config.js
├── postcss.config.js
└── .gitignore
```

## 🚀 Getting Started

### Prerequisites

- Node.js 18+
- npm or yarn
- Backend API running on `http://localhost:8000`

### Installation

```bash
cd frontend
npm install
```

### Development

```bash
npm run dev
```

The app will be available at `http://localhost:5173`

The Vite dev server proxies `/api` requests to `http://localhost:8000`.

### Build for Production

```bash
npm run build
```

Output will be in the `dist/` directory.

### Type Checking

```bash
npm run type-check
```

### Linting

```bash
npm run lint
```

## 🔐 Authentication

The frontend uses JWT-based authentication:

1. **Login/Register** at `/login`
2. Tokens stored in `localStorage` (`hcai_token`, `hcai_token_expiry`, `hcai_user`)
3. Automatic token refresh on app load
4. Role-based route protection

## 🤖 Chat Features

### Streaming (SSE)

The chat uses Server-Sent Events for real-time token streaming:

```typescript
for await (const chunk of api.chatStream({ message, conversation_id })) {
  // chunk.type: 'metadata' | 'content' | 'tool_call' | 'citation' | 'done'
}
```

### Agent Types

- `patient_assistant` - General health information
- `doctor_assistant` - Clinical decision support
- `hospital_assistant` - Administrative workflows
- `document_intelligence` - Document processing

### Message Features

- Markdown-like formatting (bold, italic, code)
- Citations with relevance scores
- Copy to clipboard
- Regenerate response (planned)
- File attachments (planned)

## 🎨 Design System

### Colors

- **Brand**: Blue/Teal scale (`brand-50` to `brand-950`)
- **Clinical**: Normal (emerald), Warning (amber), Critical (red), Pending (indigo)
- **Background**: Slate 950 (dark mode)

### Components

- **Glass panels**: `glass-panel` - frosted glass effect
- **Buttons**: `btn-brand`, `btn-emerald`, `btn-amber`, `btn-ghost`, `btn-outline`
- **Inputs**: `glass-input` - dark themed inputs
- **Status chips**: `status-normal`, `status-warning`, `status-critical`, `status-pending`

## 📱 Responsive Breakpoints

- **Mobile**: < 640px (sidebar becomes drawer)
- **Tablet**: 640px - 1024px
- **Desktop**: > 1024px

## 🔧 Configuration

### Environment Variables

Create `.env` file:

```env
VITE_API_URL=http://localhost:8000/api/v1
VITE_WS_URL=ws://localhost:8000
VITE_APP_NAME=Healthcare AI Agent
```

### API Proxy

Vite dev server proxies `/api` to backend (configured in `vite.config.ts`):

```typescript
server: {
  proxy: {
    '/api': {
      target: 'http://localhost:8000',
      changeOrigin: true,
    },
  },
}
```

## 🧪 Testing

```bash
# Run tests (when implemented)
npm test

# Run tests with coverage
npm run test:coverage
```

## 📦 Deployment

### Docker

```dockerfile
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

### Static Hosting (S3 + CloudFront)

1. Run `npm run build`
2. Upload `dist/` contents to S3 bucket
3. Configure CloudFront distribution
4. Set up custom domain via Route 53

## 🔒 Security

- Content Security Policy headers recommended
- HTTPS required in production
- JWT tokens stored securely
- Role-based access control on routes
- Input validation on all forms

## 📝 License

Part of the Healthcare AI Agent platform.