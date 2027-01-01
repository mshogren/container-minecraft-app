import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { useMutation, useQuery, UseMutationState } from 'urql';
import { EmptyMutationState, GraphQLComponent } from './GraphQLComponents';
import {
  ServerByIdDocument,
  StartServerDocument,
  StatusEnum as ServerStatus,
  StopServerDocument,
  TypeEnum as ServerType,
} from './gql/graphql';
import type {
  ServerByIdQuery,
  ServerByIdQueryVariables,
  StartServerMutation,
  StartServerMutationVariables,
  StopServerMutation,
  StopServerMutationVariables,
} from './gql/graphql';
import { formatDate, getEnumKeyByEnumValue } from './utils';

function ServerDetails() {
  const { serverId } = useParams();

  const response = useQuery({
    query: ServerByIdDocument,
    variables: { serverId: serverId ?? '' },
    requestPolicy: 'network-only',
  });

  const [initialStartResult, startServer] = useMutation(StartServerDocument);
  const [startResult, setStartResult] = useState(initialStartResult);
  const [initialStopResult, stopServer] = useMutation(StopServerDocument);
  const [stopResult, setStopResult] = useState(initialStopResult);

  const handleStartClick = () => {
    setStartResult({ ...startResult, fetching: true });
    startServer({ serverId: serverId ?? '' }).then((result) =>
      setStartResult({ ...result, fetching: false } as UseMutationState<
        StartServerMutation,
        StartServerMutationVariables
      >)
    );
  };

  const handleStopClick = () => {
    setStopResult({ ...stopResult, fetching: true });
    stopServer({ serverId: serverId ?? '' }).then((result) =>
      setStopResult({ ...result, fetching: false } as UseMutationState<
        StopServerMutation,
        StopServerMutationVariables
      >)
    );
  };

  const serverDetails = (
    transientStatus: string | undefined,
    { server }: ServerByIdQuery
  ) => {
    const { created, name, ports, started, status, type } = server;
    const formattedPorts =
      ports.length > 0 ? (
        ports.map((p) =>
          p.hostPort ? `${window.location.hostname}:${p.hostPort} ` : ''
        )
      ) : (
        <span>&nbsp;</span>
      );
    const buttonText =
      transientStatus ??
      (status === ServerStatus.Unavailable ? 'Start' : 'Stop');
    const buttonTitle = buttonText.toLowerCase();
    const buttonDisabled = transientStatus !== undefined;
    const handleButtonClick =
      status === ServerStatus.Unavailable ? handleStartClick : handleStopClick;

    return (
      <div>
        <form className="pure-form">
          <fieldset>
            <button
              title={buttonTitle}
              className="pure-button"
              type="button"
              disabled={buttonDisabled}
              onClick={handleButtonClick}
            >
              {buttonText}
            </button>
          </fieldset>
        </form>
        <table className="pure-table vertical-table">
          <thead>
            <tr>
              <th>Name</th>
            </tr>
            <tr>
              <th>Type</th>
            </tr>
            <tr>
              <th>Status</th>
            </tr>
            <tr>
              <th>Ports</th>
            </tr>
            <tr>
              <th>Started</th>
            </tr>
            <tr>
              <th>Created</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>{name}</td>
            </tr>
            <tr>
              <td>{getEnumKeyByEnumValue(ServerType, type)}</td>
            </tr>
            <tr>
              <td>{getEnumKeyByEnumValue(ServerStatus, status)}</td>
            </tr>
            <tr>
              <td>{formattedPorts}</td>
            </tr>
            <tr>
              <td>{formatDate(new Date(started))}</td>
            </tr>
            <tr>
              <td>{formatDate(new Date(created))}</td>
            </tr>
          </tbody>
        </table>
      </div>
    );
  };

  return (
    <div className="content">
      <GraphQLComponent<ServerByIdQuery, ServerByIdQueryVariables>
        content={{
          response,
          successRenderer: serverDetails.bind(null, undefined),
        }}
        mutations={[
          {
            result: startResult,
            loadingRenderer: serverDetails.bind(null, 'Starting'),
            onErrorClick: () => {
              setStartResult(EmptyMutationState);
            },
          },
          {
            result: stopResult,
            loadingRenderer: serverDetails.bind(null, 'Stopping'),
            onErrorClick: () => {
              setStopResult(EmptyMutationState);
            },
          },
        ]}
      />
    </div>
  );
}

export default ServerDetails;
