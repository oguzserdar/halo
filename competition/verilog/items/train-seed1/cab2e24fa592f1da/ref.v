module stage_b60893_tbl (
    input clk,
    input rst_n,
    input [1:0] x,
    output [3:0] y
);
  reg [2:0] st;
  reg [3:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 3'd0;
    else
      case (st)
        3'd0: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd1: case (x) 2'd0: st <= 3'd1; 2'd1: st <= 3'd2; 2'd2: st <= 3'd4; 2'd3: st <= 3'd7; endcase
        3'd2: case (x) 2'd0: st <= 3'd2; 2'd1: st <= 3'd4; 2'd2: st <= 3'd5; 2'd3: st <= 3'd6; endcase
        3'd3: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd4: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd5: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd6: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd7: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 4'd0;
      3'd1: o = 4'd0;
      3'd2: o = 4'd0;
      3'd3: o = 4'd10;
      3'd4: o = 4'd8;
      3'd5: o = 4'd9;
      3'd6: o = 4'd12;
      3'd7: o = 4'd11;
      default: o = 4'd0;
    endcase
  end
  assign y = o;
endmodule

module stage_b60893 (
    input clk,
    input rst_n,
    input [1:0] cin,
    output dispense,
    output [2:0] ret
);
  wire [1:0] x_w = {cin};
  wire [3:0] y_w;
  stage_b60893_tbl u_tbl (.clk(clk), .rst_n(rst_n), .x(x_w), .y(y_w));
  assign {dispense, ret} = y_w;
endmodule
