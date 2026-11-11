import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { KnowledgeBase, Quiz } from './KnowledgeBase'
import { questions, topics } from './knowledge'

describe('chapter-specific knowledge and assessment', () => {
  it.each(topics)('authors at least seven valid questions for $title', topic => {
    const items = questions(topic)
    expect(items).toHaveLength(7)
    expect(new Set(items.map(item => item.prompt)).size).toBe(7)
    for (const item of items) {
      expect(item.choices).toHaveLength(4)
      expect(new Set(item.choices).size).toBe(4)
      expect(item.choices.filter(choice => choice === item.correct)).toHaveLength(1)
      expect(item.explanation.length).toBeGreaterThan(30)
    }
  })
  it('shows the code explanation without exposing internal templates', () => {
    render(<MemoryRouter initialEntries={['/knowledge/code']}><Routes><Route path="/knowledge/:topicId" element={<KnowledgeBase />} /></Routes></MemoryRouter>)
    expect(screen.getByRole('heading', { name: 'Explain the Code' })).toBeInTheDocument()
    expect(screen.getByText(/navigator_agent.py: six-node StateGraph/)).toBeInTheDocument()
    expect(screen.queryByText('Use synthetic source evidence only.')).not.toBeInTheDocument()
  })
  it('grades correct answers, explains them and resets', async () => {
    const user = userEvent.setup()
    render(<Quiz />)
    for (const item of questions(topics[0])) await user.click(screen.getByRole('radio', { name: item.correct }))
    await user.click(screen.getByRole('button', { name: 'Grade my answers' }))
    expect(screen.getByRole('status')).toHaveTextContent('Score: 7 / 7')
    expect(screen.getByRole('button', { name: 'Grade my answers' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Reset this topic' }))
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
    expect(screen.getAllByRole('radio').every(input => !(input as HTMLInputElement).checked)).toBe(true)
  })
  it('switches topics and renders seven questions per topic', async () => {
    const user = userEvent.setup()
    render(<Quiz />)
    await user.click(screen.getByRole('button', { name: /Term glossary/ }))
    expect(screen.getByRole('heading', { name: 'Term glossary' })).toBeInTheDocument()
    expect(screen.getAllByRole('group')).toHaveLength(7)
  })
})
