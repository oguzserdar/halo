module cell_9ef495 (
    input clk,
    input rst_n,
    input en,
    input load,
    input [3:0] din,
    output reg [3:0] q
);
  wire fb = q[1] ^ q[2] ^ q[3];
  always @(posedge clk) begin
    if (!rst_n) q <= 4'd7;
    else if (load) q <= din;
    else if (en) q <= {q[2:0], fb};
  end
endmodule
