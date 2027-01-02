import { describe, expect, it, vi } from 'vitest';
import '@testing-library/jest-dom/vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { InfiniteListbox, Listbox } from './Listboxes';

const items = [
  { key: 'a', value: 'A', text: 'Alpha' },
  { key: 'b', value: 'B', text: 'Beta' },
];

describe('Listbox', () => {
  it('renders items, selection and the hidden input', () => {
    const { container } = render(
      <Listbox
        items={items}
        selected="B"
        handleClick={() => {}}
        className="my-list"
      />
    );

    expect(container.firstChild).toHaveClass('list-container', 'my-list');
    const alpha = screen.getByText('Alpha');
    expect(alpha.tagName).toBe('OPTION');
    expect(alpha).toHaveAttribute('value', 'A');
    expect(alpha.style.paddingLeft).toBe('0.5em');
    expect(alpha.style.cursor).toBe('default');
    expect(alpha.style.backgroundColor).toBe('');
    expect(screen.getByText('Beta').style.backgroundColor).toBe('lightblue');

    const hidden = screen.getByTitle('hidden');
    expect(hidden).toHaveValue('B');
    expect(hidden).toBeRequired();
  });

  it('calls handleClick when an option is clicked', async () => {
    const handleClick = vi.fn();
    render(
      <Listbox
        items={items}
        selected=""
        handleClick={handleClick}
        className="my-list"
      />
    );

    await userEvent.click(screen.getByText('Alpha'));

    expect(handleClick).toHaveBeenCalledTimes(1);
  });

  it('marks an empty selection invalid on focus', async () => {
    const { container } = render(
      <Listbox
        items={items}
        selected=""
        handleClick={() => {}}
        className="my-list"
      />
    );

    const list = container.querySelector('.input-container');
    expect(list).not.toHaveClass('invalid');

    await userEvent.click(screen.getByTitle('hidden'));

    expect(list).toHaveClass('input-container', 'invalid');
  });

  it('does not mark a non-empty selection invalid on focus', async () => {
    const { container } = render(
      <Listbox
        items={items}
        selected="A"
        handleClick={() => {}}
        className="my-list"
      />
    );

    await userEvent.click(screen.getByTitle('hidden'));

    expect(container.querySelector('.input-container')).not.toHaveClass(
      'invalid'
    );
  });
});

describe('InfiniteListbox', () => {
  const baseProps = {
    hasNextPage: false,
    isNextPageLoading: false,
    hasError: false,
    items,
    loadNextPage: () => Promise.resolve(),
    selected: 'B',
    handleClick: () => {},
    className: 'inf-list',
  };

  it('renders items, selection and handles clicks', async () => {
    const handleClick = vi.fn();
    const { container } = render(
      <InfiniteListbox {...baseProps} handleClick={handleClick} />
    );

    expect(container.firstChild).toHaveClass('list-container', 'inf-list');
    expect(screen.getByText('Alpha').tagName).toBe('OPTION');
    expect(screen.getByText('Beta').style.backgroundColor).toBe('lightblue');
    expect(screen.getByTitle('hidden')).toHaveValue('B');

    await userEvent.click(screen.getByText('Alpha'));

    expect(handleClick).toHaveBeenCalledTimes(1);
  });

  it('shows a loading row while more pages remain', async () => {
    const loadNextPage = vi.fn(() => Promise.resolve());
    render(
      <InfiniteListbox
        {...baseProps}
        hasNextPage
        isNextPageLoading
        items={[items[0]]}
        loadNextPage={loadNextPage}
        selected=""
      />
    );

    expect(screen.getByText('Alpha')).toBeTruthy();
    expect(screen.getByText('Loading...')).toBeTruthy();
    expect(loadNextPage).not.toHaveBeenCalled();
  });

  it('loads the next page when the loading row is rendered', async () => {
    const loadNextPage = vi.fn(() => Promise.resolve());
    render(
      <InfiniteListbox
        {...baseProps}
        hasNextPage
        items={[items[0]]}
        loadNextPage={loadNextPage}
        selected=""
      />
    );

    await waitFor(() => expect(loadNextPage).toHaveBeenCalled());
  });

  it('renders an error row when the request failed', () => {
    render(<InfiniteListbox {...baseProps} hasError />);

    expect(screen.getAllByText('Error :(').length).toBeGreaterThan(0);
    expect(screen.queryByText('Alpha')).toBeNull();
  });

  it('marks an empty selection invalid on focus', async () => {
    const { container } = render(
      <InfiniteListbox {...baseProps} selected="" />
    );

    await userEvent.click(screen.getByTitle('hidden'));

    expect(container.querySelector('.input-container')).toHaveClass('invalid');
  });
});
