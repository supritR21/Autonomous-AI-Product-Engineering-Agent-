import './globals.css';
import {Suspense} from 'react';
import AppShell from '@/components/app-shell';
export default function RootLayout({children}:{children:React.ReactNode}) { return <html lang="en"><body><Suspense fallback={children}><AppShell>{children}</AppShell></Suspense></body></html>; }
