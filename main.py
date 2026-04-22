import argparse
import sys
from src.discovery import HOPWADiscovery
from src.downloader import HOPWADownloader

def main():
    parser = argparse.ArgumentParser(
        description="HUD HOPWA CAPER Bulk Downloader - Nationwide Extraction Suite"
    )
    
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--discover", 
        action="store_true", 
        help="Run discovery phase to map states, grantees, and document links."
    )
    group.add_argument(
        "--download", 
        action="store_true", 
        help="Run the parallel downloader phase to retrieve and zip documents."
    )
    
    parser.add_argument(
        "--states", 
        nargs="+", 
        help="Optional: List of specific state codes to process (e.g., CA NY TX)."
    )
    parser.add_argument(
        "--workers", 
        type=int, 
        default=10, 
        help="Number of parallel download threads (default: 10)."
    )

    args = parser.parse_args()

    if args.discover:
        discovery = HOPWADiscovery()
        discovery.run(states=args.states)
        
    elif args.download:
        downloader = HOPWADownloader(max_workers=args.workers)
        downloader.run()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nProcess interrupted by user. Exiting gracefully.")
        sys.exit(0)
    except Exception as e:
        print(f"\nFATAL ERROR: {e}")
        sys.exit(1)
