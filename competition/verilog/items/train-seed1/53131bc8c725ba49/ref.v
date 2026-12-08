module block_152faf (
    input clk,
    input rst_n,
    input en,
    input din,
    output reg [2:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 3'd0;
    else if (en) q <= {q[1:0], din};
  end
endmodule
