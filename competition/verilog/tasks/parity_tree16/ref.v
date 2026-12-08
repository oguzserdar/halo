module parity_tree16 (
  input  [15:0] data,
  output parity,
  output [3:0] nib_par
);
  assign nib_par[0] = ^data[3:0];
  assign nib_par[1] = ^data[7:4];
  assign nib_par[2] = ^data[11:8];
  assign nib_par[3] = ^data[15:12];
  assign parity = ^nib_par;
endmodule
