import './globals.css';
import Link from 'next/link';
import AppProvider from '@/components/AppProvider';
import Header from '@/components/Header';
import ChatWidget from '@/components/ChatWidget';

export const metadata = {
  title: 'B-POWER · Compare & Shop',
  description: 'Compare quick-commerce prices and shop from multiple vendors',
  manifest: '/manifest.webmanifest',
  icons: { icon: '/icon-192.png', apple: '/icon-192.png' },
};
export const viewport = { width: 'device-width', initialScale: 1, themeColor: '#000000' };

// runs before first paint so there is no light/dark flash
const themeScript = "document.documentElement.dataset.theme=localStorage.getItem('theme')||'dark'";

export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: themeScript }} /></head>
      <body>
        <AppProvider>
          <Header />
          <main id="app">{children}</main>
          <footer className="foot">
            <nav aria-label="More">
              <Link href="/favourites">Favourites</Link><Link href="/real">Prices by store</Link>
              <Link href="/list">Smart list</Link><Link href="/shop">Marketplace</Link>
            </nav>
            Prices are recorded by shoppers (Open Prices, ODbL) and dated; they are not live. Product photos © their owners via{' '}
            <a href="https://world.openfoodfacts.org" target="_blank" rel="noopener noreferrer">Open Food Facts</a> contributors (CC BY-SA);
            brand names belong to their respective owners. Wholesale mandi prices: data.gov.in, Ministry of Agriculture (GODL-India).</footer>
          <ChatWidget />
        </AppProvider>
      </body>
    </html>
  );
}
