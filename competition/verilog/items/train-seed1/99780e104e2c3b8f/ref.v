module block_1aebec (
    input clk,
    input rst_n,
    input en,
    input din,
    output reg [2:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 3'd0;
    else if (en) q <= {din, q[2:1]};
  end
endmodule
