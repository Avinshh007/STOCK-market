import React from 'react'
import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { Navbar } from './Navbar'

export const MainLayout: React.FC = () => {
  return (
    <div className="flex h-screen w-full overflow-hidden bg-[#0B0E14] text-slate-100 font-sans">
      {/* Collapsible Left Navigation Sidebar */}
      <Sidebar />

      {/* Main Column */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Top Header Bar */}
        <Navbar />

        {/* Scrollable Page Content Container */}
        <main className="flex-1 overflow-y-auto p-5 bg-[#0B0E14]">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
