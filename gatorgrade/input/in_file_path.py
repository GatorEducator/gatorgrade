"""Generates a list of commands to be run through gatorgrader."""

from collections import namedtuple
from pathlib import Path
from typing import Any, List, Optional

import yaml

from gatorgrade.input.set_up_shell import run_setup

# represent data for a check from the configuration file.
# every check will have data (i.e., "check") and some may also have a "file_context",
# which is a file path associated with the check to be used when running the check.
CheckData = namedtuple("CheckData", ["file_context", "check"])

# define the default encoding
DEFAULT_ENCODING = "utf8"

# define the number of elements in YAML data that includes setup commands
DATA_WITH_SETUP_LENGTH = 2

# define the error messages for a configuration file that does
# not have the expected structure of YAML documents
NO_CHECKS_ERROR = "The configuration file does not contain a list of checks."
EXTRA_DOCUMENTS_ERROR_FMT = (
    "The configuration file must contain one list of checks after the "
    "optional front matter, but it contains {} lists of checks."
)
CHECKS_NOT_LIST_ERROR_FMT = (
    "The checks must be a YAML list, but got a value of type {}."
)


def parse_yaml_file(file_path: Path) -> List[Any]:
    """Parse a YAML file and return its contents as a list of dictionaries."""
    # confirm that the file exists before attempting to read from it
    if file_path.exists():
        # read the contents of the specified file using the default
        # encoding and then parse that file using the yaml package
        with open(file_path, encoding=DEFAULT_ENCODING) as file:
            # after parsing with the yaml module, return a list
            # of all of the contents specified in the file
            data = yaml.load_all(file, Loader=yaml.FullLoader)
            return list(data)
    # some aspect of the file does not exist
    # (i.e., wrong file or wrong directory)
    # and thus parsing with YAML is not possible;
    # return a blank list that calling function handles
    return []


def remove_empty_documents(data: List[Any]) -> List[Any]:
    """Return YAML documents after removing empty documents.

    Empty documents come from stray --- separators and are ignored by
    both check parsing and front-matter metadata readers.

    Args:
        data: The list of documents returned by parse_yaml_file.

    Returns:
        A new list containing only the non-empty YAML documents.

    """
    return [document for document in data if document is not None]


def reformat_yaml_data(data: List[Any]) -> List[CheckData]:
    """Reformat the raw data from a YAML file into a list of tuples."""
    reformatted_data: List[CheckData] = []
    front_matter = None
    # empty documents come from stray separators and are ignored
    documents = remove_empty_documents(data)
    # the first document is front matter with the setup commands
    # only when it is a mapping, regardless of the number of documents
    if documents and isinstance(documents[0], dict):
        front_matter = documents[0]
        # removes the setup commands
        documents = documents[1:]
    if not documents:
        raise ValueError(NO_CHECKS_ERROR)
    if len(documents) > 1:
        raise ValueError(EXTRA_DOCUMENTS_ERROR_FMT.format(len(documents)))
    if not isinstance(documents[0], list):
        raise ValueError(
            CHECKS_NOT_LIST_ERROR_FMT.format(type(documents[0]).__name__)
        )
    # run the setup commands only after confirming that the
    # structure of the configuration file is valid
    if front_matter is not None:
        run_setup(front_matter)
    add_checks_to_list(None, documents[0], reformatted_data)
    return reformatted_data


def add_checks_to_list(
    path: Optional[str],
    data_list: List[Any],
    reformatted_data: List[CheckData],
) -> None:
    """Recursively loop through the data and add checks that are found to the reformatted list."""
    # saves the current path to keep track of the location
    current_path = path
    for ddict in data_list:
        for item in ddict:
            if isinstance(
                ddict[item], list
            ):  # checks if the current dictionary has another list as its value
                if not path:
                    path = item
                else:
                    path = f"{path}/{item}"
                # runs this same function on the list inside of a dictionary
                add_checks_to_list(path, ddict[item], reformatted_data)
                path = current_path
            # adds the current check to the reformatted data list
            else:
                reformatted_data.append(
                    CheckData(file_context=path, check=ddict)
                )
                break
