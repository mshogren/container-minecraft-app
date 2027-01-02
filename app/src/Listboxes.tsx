import { MouseEventHandler, useState } from 'react';
import { List, type ListProps, type RowComponentProps } from 'react-window';
import { useInfiniteLoader } from 'react-window-infinite-loader';

function noop() {}

interface ListBoxItem {
  key: string;
  value: string;
  text: string;
}

interface ListboxRowProps {
  items: ListBoxItem[];
  selected: string;
  handleClick: MouseEventHandler<HTMLOptionElement>;
  hasError?: boolean;
  hasNextPage?: boolean;
}

function ListboxRow({
  index,
  style,
  items,
  selected,
  handleClick,
  hasError = false,
  hasNextPage = false,
}: RowComponentProps<ListboxRowProps>) {
  if (hasError) return <div style={style}>Error :(</div>;
  if (hasNextPage && index >= items.length)
    return (
      <div style={style}>
        <div className="loader-sm">Loading...</div>
      </div>
    );

  const { key, value, text } = items[index];
  const backgroundColor =
    value === selected ? 'lightblue' : style.backgroundColor;
  return (
    <option
      key={key}
      value={value}
      style={{
        ...style,
        paddingLeft: '0.5em',
        backgroundColor,
        cursor: 'default',
      }}
      onClick={handleClick}
    >
      {text}
    </option>
  );
}

function ListboxBase({
  className,
  selected,
  rowCount,
  rowProps,
  onRowsRendered,
}: {
  className: string;
  selected: string;
  rowCount: number;
  rowProps: ListboxRowProps;
  onRowsRendered?: ListProps<ListboxRowProps>['onRowsRendered'];
}) {
  const [validated, setValidated] = useState(false);
  const handleFocus = () => {
    setValidated(true);
  };

  return (
    <div className={`list-container ${className}`}>
      <List
        className={`input-container${validated && !selected ? ' invalid' : ''}`}
        rowComponent={ListboxRow}
        rowCount={rowCount}
        rowHeight={30}
        rowProps={rowProps}
        onRowsRendered={onRowsRendered}
        style={{ height: '150px' }}
      />
      <input
        className="list-container-hidden-input"
        title="hidden"
        type="text"
        value={selected}
        required
        onFocus={handleFocus}
        onChange={noop}
      />
    </div>
  );
}

export function InfiniteListbox(props: {
  hasNextPage: boolean;
  isNextPageLoading: boolean;
  hasError: boolean;
  items: ListBoxItem[];
  loadNextPage: () => Promise<void>;
  selected: string;
  handleClick: MouseEventHandler<HTMLOptionElement>;
  className: string;
}) {
  const {
    hasNextPage,
    isNextPageLoading,
    hasError,
    items,
    loadNextPage,
    selected,
    handleClick,
    className,
  } = props;

  const itemCount = hasNextPage ? items.length + 1 : items.length;
  const loadMoreItems = () =>
    isNextPageLoading ? new Promise<void>(() => {}) : loadNextPage();
  const isItemLoaded = (index: number) => !hasNextPage || index < items.length;

  const onRowsRendered = useInfiniteLoader({
    isRowLoaded: isItemLoaded,
    loadMoreRows: loadMoreItems,
    rowCount: itemCount,
  });

  return (
    <ListboxBase
      className={className}
      selected={selected}
      rowCount={itemCount}
      rowProps={{ items, selected, handleClick, hasError, hasNextPage }}
      onRowsRendered={onRowsRendered}
    />
  );
}

export function Listbox(props: {
  items: ListBoxItem[];
  selected: string;
  handleClick: MouseEventHandler<HTMLOptionElement>;
  className: string;
}) {
  const { items, selected, handleClick, className } = props;

  return (
    <ListboxBase
      className={className}
      selected={selected}
      rowCount={items.length}
      rowProps={{ items, selected, handleClick }}
    />
  );
}
