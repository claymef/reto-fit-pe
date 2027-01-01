import { BrowserRouter } from 'react-router-dom'
import { AuthProvider } from '../auth/AuthProvider'
import { AppRoutes } from './routes'
import { ColdStartNotice } from './ColdStartNotice'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ColdStartNotice />
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}
