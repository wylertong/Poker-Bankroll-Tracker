import pandas as pd
import numpy as np
import glob
import os

# Put your exact Venmo display name here (as it appears in the 'To' column)
YOUR_NAME = "Tyler Wong" 

def clean_amount(val):
    """Cleans currency strings and converts to float, stripping spaces."""
    if pd.isna(val):
        return 0.0
    clean_str = str(val).replace('$', '').replace(',', '').replace('+', '').replace(' ', '')
    try:
        return float(clean_str)
    except ValueError:
        return 0.0

def load_and_clean_venmo(folder_path):
    """Loads Venmo CSVs and categorizes transactions based on the 'To' column."""
    search_pattern = os.path.join(folder_path, "*.csv")
    csv_files = glob.glob(search_pattern)
    
    if not csv_files:
        return pd.DataFrame(columns=['Date', 'Platform', 'Contact', 'Memo', 'Amount', 'Category'])
    
    list_of_dfs = []
    for filepath in csv_files:
        df = pd.read_csv(filepath, skiprows=2)
        df.columns = df.columns.str.strip() 
        
        df['Date'] = pd.to_datetime(df['Datetime'], errors='coerce')
        df['Memo'] = df['Note'].fillna('')
        df['Amount'] = df['Amount (total)'].apply(clean_amount)
        df['Platform'] = 'Venmo'
        
        # Determine Contact based on direction
        amount_col = df['Amount (total)'].astype(str).str.strip()
        df['Contact'] = df['To'].where(amount_col.str.startswith('-'), df['From'])
        
        # SOURCE-SPECIFIC CATEGORIZATION:
        # If 'To' is your name, it's a Payout. If it's someone else, it's a Buy-in.
        df['Category'] = np.where(df['To'].str.strip() == YOUR_NAME, 'Payout', 'Buy-in')
        
        list_of_dfs.append(df[['Date', 'Platform', 'Contact', 'Memo', 'Amount', 'Category']])
        
    return pd.concat(list_of_dfs, ignore_index=True)

def load_and_clean_zelle(folder_path):
    """Loads all Zelle CSVs from a folder, cleans prefixes, and separates the Memo cleanly."""
    search_pattern = os.path.join(folder_path, "*.csv")
    csv_files = glob.glob(search_pattern)
    
    if not csv_files:
        print(f"Warning: No Zelle CSV files found in folder '{folder_path}'")
        return pd.DataFrame(columns=['Date', 'Platform', 'Contact', 'Memo', 'Amount', 'Category'])

    list_of_dfs = []
    
    for filepath in csv_files:
        df = pd.read_csv(filepath)
        df.columns = df.columns.str.strip()
        
        df['Date'] = pd.to_datetime(df.get('Date', df.index), errors='coerce')
        
        # Grab the most detailed description USAA provides
        raw_desc = df.get('Original Description', df.get('Description', '')).astype(str)
        
        # 1. Strip the "Zelle: " prefix entirely
        clean_desc = raw_desc.str.replace(r'(?i)^(zelle:\s*|zelle transfer to\s*)', '', regex=True).str.strip()
        
        # 2. Separate Contact and Memo based on a dash delimiter 
        split_desc = clean_desc.str.split(r'\s*-\s*', n=1, expand=True)
        
        df['Contact'] = split_desc[0]
        
        if split_desc.shape[1] > 1:
            df['Memo'] = split_desc[1].fillna('')
        else:
            df['Memo'] = ''
            
        df['Amount'] = df['Amount'].apply(clean_amount)
        df['Platform'] = 'Zelle (USAA)'
        
        # SOURCE-SPECIFIC CATEGORIZATION:
        df['Category'] = np.where(df['Amount'] < 0, 'Buy-in', 'Payout')
        
        list_of_dfs.append(df[['Date', 'Platform', 'Contact', 'Memo', 'Amount', 'Category']])
        
    return pd.concat(list_of_dfs, ignore_index=True)

def track_bankroll(venmo_path, zelle_path):
    """Main workflow to track poker bankroll."""
    
    # 1. Load Data (now carrying their own 'Category' tags)
    venmo_df = load_and_clean_venmo(venmo_path)
    zelle_df = load_and_clean_zelle(zelle_path)
    all_transactions = pd.concat([venmo_df, zelle_df], ignore_index=True)

    if all_transactions.empty:
        print("No transactions loaded. Check your file paths.")
        return

    # 2. Filtering Criteria
    keywords = ['poker', 'buy in', 'buy-in', 'cash out', '♠️', 'chips', 'pok', 'pook', 'poke', 'piks', 'poks']
    keyword_pattern = '(?i)' + '|'.join(keywords)
    
    poker_buddies = ['Daniel Ko', 'Dexter Xu', 'Ryan Xu', 'Branden Calma', 'Kaviki Vang', 'Calvin Chen', 'Jeffrey Moe', 'Kevin Oh', 'John Nguyen', 'Timothy Yik', 'Michael Bao', 'Quentin Civelli', 'Yash Borkar']
    buddy_pattern = '(?i)' + '|'.join(poker_buddies)

    is_poker_memo = all_transactions['Memo'].str.contains(keyword_pattern, na=False)
    is_poker_contact = all_transactions['Contact'].str.contains(buddy_pattern, na=False)
    
    exclude_keywords = ['football', 'bracket', 'thai', '☕️', 'bnb', 'jorribee', 'food', 'footbal', 'Foo', 'Grub', 'Lil']
    exclude_pattern = '(?i)' + '|'.join(exclude_keywords)
    is_not_excluded = ~all_transactions['Memo'].str.contains(exclude_pattern, na=False)

    # 3. Apply Filters
    is_valid_zelle = ~((all_transactions['Platform'] == 'Zelle (USAA)') & ~all_transactions['Contact'].str.contains('(?i)kevin oh', na=False))
    poker_df = all_transactions[(is_poker_memo | is_poker_contact) & is_not_excluded & is_valid_zelle].copy()

    # 4. Calculate Metrics
    # Ensure buy-ins are displayed as negative or adjusted appropriately for calculation
    total_buy_ins = poker_df[poker_df['Category'] == 'Buy-in']['Amount'].sum()
    total_payouts = poker_df[poker_df['Category'] == 'Payout']['Amount'].sum()
    net_profit = total_payouts + total_buy_ins # Buy-ins are naturally negative numbers

    # 5. Display Results
    print("=== Poker Bankroll Summary ===")
    print(f"Total Buy-ins: ${abs(total_buy_ins):.2f}")
    print(f"Total Payouts: ${total_payouts:.2f}")
    
    if net_profit > 0:
        print(f"Net Profit: +${net_profit:.2f} 💰 Great job!")
    elif net_profit < 0:
        print(f"Net Loss: -${abs(net_profit):.2f} 📉 Keep grinding!")
    else:
        print("Net Profit: $0.00 ⚖️ Breaking even.")
        
    print("\n=== Transaction History ===")
    poker_df = poker_df.sort_values(by='Date')
    print(poker_df.to_string(index=False))


# --- Execute the code ---
if __name__ == "__main__":
    # Point BOTH of these to their respective folders now!
    venmo_folder = 'data/Venmo Transactions' 
    
    # UPDATE THIS PATH to point to your new Zelle folder
    zelle_folder = 'data/Zelle Transactions' 
    
    track_bankroll(venmo_folder, zelle_folder)