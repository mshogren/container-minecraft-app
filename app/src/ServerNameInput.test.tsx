import { describe, expect, it, vi } from 'vitest';
import '@testing-library/jest-dom/vitest';
import type { ChangeEvent } from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ServerNameInput } from './ServerNameInput';

describe('ServerNameInput', () => {
  it('renders the input attributes and value', () => {
    const { container } = render(
      <ServerNameInput name="server" onChange={() => {}} />
    );

    const input = screen.getByPlaceholderText('Server name');
    expect(input).toHaveAttribute('type', 'text');
    expect(input).toHaveAttribute(
      'title',
      'A name must be valid ASCII and may contain lowercase and uppercase letters, digits, underscores, periods and dashes. A name may not start with a period or a dash and may contain a maximum of 128 characters.'
    );
    expect(input).toHaveAttribute(
      'pattern',
      '^[a-zA-Z0-9_][a-zA-Z0-9_\\.-]{0,127}$'
    );
    expect(input).toBeRequired();
    expect(input).toHaveValue('server');
    expect(container.firstChild).toHaveClass('pure-u-1');
  });

  it('calls onChange with each typed value', async () => {
    const values: string[] = [];
    const onChange = vi.fn((event: ChangeEvent<HTMLInputElement>) => {
      values.push(event.target.value);
    });
    render(<ServerNameInput name="" onChange={onChange} />);

    await userEvent.type(screen.getByPlaceholderText('Server name'), 'abc');

    expect(onChange).toHaveBeenCalledTimes(3);
    expect(values).toEqual(['a', 'b', 'c']);
  });
});
