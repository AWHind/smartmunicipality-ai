import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { FallbackImage, FallbackImg } from '@/components/shared/fallback-image'

describe('illustrations absentes du dépôt', () => {
  it('affiche l’image quand le fichier existe', () => {
    render(<FallbackImg src="/images/road-1.png" alt="Route" className="aspect-[4/3] w-full" />)
    expect(screen.getByRole('img', { name: 'Route' })).toHaveAttribute('src', '/images/road-1.png')
  })

  it('remplace une vignette introuvable par un bloc neutre de même taille', () => {
    const { container } = render(<FallbackImg src="/images/absente.png" alt="Route" className="aspect-[4/3] w-full" />)
    fireEvent.error(screen.getByRole('img', { name: 'Route' }))
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
    expect(container.firstElementChild).toHaveClass('aspect-[4/3]', 'w-full', 'bg-muted')
  })

  it('masque une illustration next/image introuvable, laissant le fond du design visible', () => {
    render(<FallbackImage src="/images/absente.png" alt="Ville" width={10} height={10} />)
    fireEvent.error(screen.getByRole('img', { name: 'Ville' }))
    expect(screen.queryByRole('img', { name: 'Ville' })).not.toBeInTheDocument()
  })

  it('détecte une image déjà en échec avant l’hydratation', () => {
    const complete = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'complete')
    Object.defineProperty(HTMLImageElement.prototype, 'complete', { configurable: true, get: () => true })
    try {
      render(<FallbackImg src="/images/absente.png" alt="Route" />)
      expect(screen.queryByRole('img')).not.toBeInTheDocument()
    } finally {
      if (complete) Object.defineProperty(HTMLImageElement.prototype, 'complete', complete)
    }
  })
})
