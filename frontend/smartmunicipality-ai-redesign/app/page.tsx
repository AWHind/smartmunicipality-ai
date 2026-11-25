import { Navbar } from '@/components/landing/navbar'
import { Hero } from '@/components/landing/hero'
import { PlatformShowcase } from '@/components/landing/platform-showcase'
import { Solutions } from '@/components/landing/solutions'
import { FinalCta, Footer, HowItWorks, Technology } from '@/components/landing/sections'

export default function HomePage() {
  return (
    <>
      <Navbar />
      <main>
        <Hero />
        <Solutions />
        <PlatformShowcase />
        <HowItWorks />
        <Technology />
        <FinalCta />
      </main>
      <Footer />
    </>
  )
}
